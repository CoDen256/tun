"""
tests/test_crawler.py — the crawl, the checks, and the two commands, against
the NRK stand-in and a real database.

WHAT IS ASSERTED, AND AGAINST WHAT. Every claim about what the crawler DID is
checked against the stand-in's own request log or against the rows it wrote —
never against a call count on a mock. "The crawler fetched this once" and
"the crawler believes it fetched this once" are different statements, and
only the first one is worth a test here.

THE DATABASE. `DATABASE_URL` from the environment if there is one (the tun
cluster, a throwaway `kvern_test`), otherwise a SQLite file per test —
`db/models.py` already spells its one JSON column as a Postgres variant, so
the SAME metadata builds on either. There is no second schema anywhere.

THE SPEED LIMIT IS LIFTED HERE, deliberately. `Limiter(max_rps=...)` is
given an absurd ceiling so a whole crawl takes a second; the limit itself is
measured in `tests/test_nrk_client.py`, from the same stand-in's log, at the
real `MAX_RPS`. Mixing the two would mean either a 70-second test file or a
rate assertion nobody trusts.
"""

from __future__ import annotations

import importlib
import json
import os
import random
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select

import paths
from crawl.runner import as_utc
from standin import INITIAL_OVERRIDES, StandIn, load_fixture

ROOT = Path(__file__).resolve().parents[1]

#: The shows the small world keeps. One of every shape the crawl has a
#: separate code path for:
#:   nattskiftet  sequential series, subtitles, two tracks to choose between
#:   loftet       every episode expired — settled by the catalogue, no request
#:   sommerhuset  `standard` series (one request per season), all Norway only
#:   fjord        playable with no subtitle track at all
#:   vinteren     a STANDALONE title, read from the programme endpoint
#:   nordover     upcoming only
#:   havet        a foreign original title — design K9's translated rule
#:   fjellgarden  `standard` series, four seasons, Nynorsk
#: HEAVY. Every test in this file drives the real crawler through the real
#: stand-in, and a crawl is a crawl: one full one is 36 s — 17 s of that is
#: Tantivy's `commit()`, 138 ms a time, 130 times — and the whole file is
#: most of the suite's wall clock. They are excluded from a bare `pytest`
#: (see pytest.ini) and run with `-m heavy`.
#:
#: WHAT THE QUICK RUN THEREFORE DOES NOT COVER, which is the point of saying
#: this here: resume after a kill, no file fetched twice, the one rate
#: limiter, 429 and Retry-After, the three passes, pause and the category
#: order, the nightly check, the week-later refetch, the monthly recheck,
#: the trial, and failure retries. Run `-m heavy` before a release and
#: whenever you touch `crawl/`, `nrk/` or `search/`.
pytestmark = pytest.mark.heavy


SMALL = ("nattskiftet", "loftet", "sommerhuset", "fjord", "vinteren", "nordover",
         "havet", "fjellgarden")


# --------------------------------------------------------------------------
# The database
# --------------------------------------------------------------------------


def _which_database(tmp_path) -> str:
    url = os.environ.get("KVERN_TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if url:
        return url
    return f"sqlite+pysqlite:///{tmp_path / 'kvern_test.sqlite3'}"


@pytest.fixture
def kvern(tmp_path, monkeypatch):
    """A clean schema and an empty `kvern_data`, for one test."""
    monkeypatch.setenv("KVERN_DATA_DIR", str(tmp_path / "data"))
    # `paths` reads the environment at import; reloading re-executes it in the
    # SAME module dict, so `subs.store`'s `from paths import original_path`
    # keeps working and sees the new directories.
    importlib.reload(paths)
    paths.ensure_dirs()

    import db.session as dbs
    from db.models import Base, Setting

    url = _which_database(tmp_path)
    dbs.DATABASE_URL = url
    dbs.reset_engine()
    engine = dbs.get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with dbs.session_scope() as session:
        session.add(Setting(id=1))

    yield SimpleWorld(url=url, data=tmp_path / "data", index=tmp_path / "data" / "index")

    dbs.reset_engine()
    if url.startswith("postgresql"):
        Base.metadata.drop_all(create_engine(url))


class SimpleWorld:
    def __init__(self, url, data, index):
        self.url, self.data, self.index = url, data, index


# --------------------------------------------------------------------------
# The stand-in and the crawler under test
# --------------------------------------------------------------------------


def trimmed(keep=SMALL) -> dict:
    fixture = load_fixture()
    shows = [s for s in fixture["shows"] if s["id"] in keep]
    names = {s["cat"] for s in shows}
    return {
        **fixture,
        "shows": shows,
        "episodes": [e for e in fixture["episodes"] if e["show"] in keep],
        "cats": [c for c in fixture["cats"] if c in names],
    }


@pytest.fixture
def nrk():
    with StandIn(fixture=trimmed()) as server:
        yield server


@pytest.fixture
def nrk_full():
    with StandIn() as server:
        yield server


class Clock:
    """A clock a test can move, so "every night at 03:00" and "31 days later"
    are assertions rather than sleeps."""

    def __init__(self, at=None):
        self.at = at or datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.at

    def shift(self, **kw):
        self.at = self.at + timedelta(**kw)
        return self.at


def build(server, world, *, clock=None, index=None, stop=None, state=None):
    """A crawler wired to the stand-in, with the speed limit lifted."""
    from crawl.runner import Crawler
    from nrk.client import NrkClient
    from nrk.limiter import Limiter
    from search.index_store import IndexWriter

    clock = clock or Clock()
    # The limit itself is measured in `tests/test_nrk_client.py`; here it is
    # lifted so a whole crawl is a second rather than two minutes.
    limiter = Limiter(state or (lambda: (100_000.0, None)), max_rps=100_000.0, stop=stop)
    client = NrkClient(server.base_url, limiter=limiter, timeout=10.0)
    crawler = Crawler(
        client,
        index=index if index is not None else IndexWriter(world.index),
        now=clock,
        stop=stop,
    )
    client.on_throttle = crawler.note_throttle
    return crawler, clock


def start(running=True, **columns):
    """What the Start button writes (`api/crawler_api.py`)."""
    from db.session import session_scope
    from settings import get_settings

    with session_scope() as session:
        s = get_settings(session)
        s.crawl_started = True
        s.crawl_running = running
        for key, value in columns.items():
            setattr(s, key, value)


def run_until_idle(crawler, limit=3000) -> int:
    steps = 0
    while steps < limit:
        if crawler.step() is None:
            return steps
        steps += 1
    raise AssertionError(f"the crawl did not settle in {limit} steps")


def rows(model, *where):
    from db.session import session_scope

    with session_scope() as session:
        return list(session.scalars(select(model).where(*where)))


def one(model, key):
    from db.session import session_scope

    with session_scope() as session:
        return session.get(model, key)


def subtitle_requests(server) -> list[str]:
    return [r["path"] for r in server.log() if r["path"].startswith("/subtitles/")]


# --------------------------------------------------------------------------
# Nothing happens until the operator says so (acceptance 26)
# --------------------------------------------------------------------------


def test_nothing_is_crawled_before_start(kvern, nrk):
    crawler, _ = build(nrk, kvern)
    for _ in range(5):
        assert crawler.step() is None
    assert nrk.log() == [], "the stand-in received a request before Start"


def test_pause_stops_all_requests(kvern, nrk):
    """Spec: "at most the programme in progress is finished, and no further
    request is made until Resume"."""
    crawler, _ = build(nrk, kvern)
    start()
    for _ in range(3):
        crawler.step()
    before = len(nrk.log())
    assert before > 0

    start(running=False)  # Pause
    for _ in range(5):
        assert crawler.step() is None
    assert len(nrk.log()) == before, "a request was made while paused"

    start(running=True)  # Resume
    crawler.step()
    assert len(nrk.log()) > before


# --------------------------------------------------------------------------
# A whole crawl (design K5)
# --------------------------------------------------------------------------


@pytest.fixture
def crawled(kvern, nrk):
    """The small world, crawled to the end."""
    crawler, clock = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    return crawler, clock


def test_a_whole_crawl_knows_every_title_season_and_episode(crawled, kvern, nrk):
    from db.models import Category, Programme, Season, Show

    shows = {s.id: s for s in rows(Show)}
    titles = {s.title for s in shows.values()}
    # Every series keeps NRK's own id; a STANDALONE title is wrapped in a show
    # of one that keeps the first part's programme id, so it is found by title.
    assert set(shows) >= set(SMALL) - {"vinteren"}
    assert "Vinteren 1951" in titles
    assert sum(1 for s in shows.values() if s.kind == "program") == 1, \
        "two parts of one standalone title must share one show"
    assert all(s.last_checked_at is not None for s in shows.values())
    assert all(s.seasons_pending == 0 for s in shows.values())

    # Every episode of the fixture, in one state each.
    expected = {e["id"] for e in trimmed()["episodes"]}
    programmes = {p.id: p for p in rows(Programme)}
    assert set(programmes) == expected
    assert all(p.state != "waiting" for p in programmes.values())

    # Categories came from NRK, in NRK's order, switched on in both lists.
    cats = rows(Category)
    assert {c.id for c in cats} >= {"drama", "culture", "documentary", "nature", "lifestyle"}
    assert all(c.search_on and c.crawl_on for c in cats)
    assert len({c.crawl_pos for c in cats}) == len(cats), "positions must be distinct"

    assert rows(Season), "a `standard` series must have season rows"


def test_the_catalogue_settles_norway_only_and_expired_without_a_request(crawled, nrk):
    """Design K5: "Norway-only and expired episodes are recognised in the
    catalogue and cost no further request"."""
    from db.models import Programme

    states = {p.id: p.state for p in rows(Programme)}
    geo = [i for i, s in states.items() if s == "geo"]
    expired = [i for i, s in states.items() if s == "expired"]
    upcoming = [i for i, s in states.items() if s == "upcoming"]
    assert geo and expired and upcoming

    asked = {r["path"] for r in nrk.log()}
    for programme_id in geo + expired + upcoming:
        assert f"/playback/manifest/program/{programme_id}" not in asked
        assert f"/subtitles/{programme_id}.vtt" not in asked


ALLOWED_PREFIXES = (
    "/medium/tv/letters/",
    "/medium/tv/categories",
    "/tv/catalog/series/",
    "/tv/catalog/programs/",
    "/playback/manifest/program/",
    "/subtitles/",
)


def test_only_the_catalogue_and_the_subtitles_are_ever_fetched(crawled, nrk):
    """Spec: "It SHALL NOT download video or audio" — and nothing else
    either. An allow-list, so a new request that nobody meant to add shows up
    as a failure rather than as traffic."""
    for request in nrk.log():
        assert request["path"].startswith(ALLOWED_PREFIXES), request["path"]
    assert not any("/img/" in r["path"] for r in nrk.log()), (
        "kvern stores artwork URLs; the browser loads the picture"
    )


def test_each_subtitle_file_is_fetched_exactly_once(crawled, nrk):
    fetched = subtitle_requests(nrk)
    assert fetched
    assert len(fetched) == len(set(fetched)), "a subtitle file was fetched twice"


def test_the_chosen_track_is_the_all_speech_one(crawled, nrk):
    """`shapes.choose_track` prefers "Norsk – på all tale"; the stand-in's
    plain track points at a two-line file, so picking the wrong one is
    loud."""
    from db.models import Programme

    programme = one(Programme, "nattskiftet-4-7")
    assert programme.subtitle_label == "Norsk – på all tale"
    assert programme.line_count > 5
    assert "/subtitles/nattskiftet-4-7.plain.vtt" not in subtitle_requests(nrk)


def test_language_and_translation_are_derived_from_what_was_stored(crawled):
    """Spec "Language and translation are derived and can be re-derived"
    (K9, K10)."""
    from db.models import Programme, Show

    nynorsk = one(Show, "fjellgarden")
    assert nynorsk.language == "nn", "NRK labels Nynorsk as plain Norwegian"

    translated = one(Show, "havet")
    assert translated.original_title == "The Deep Water"
    assert translated.translated == "yes"

    norwegian = one(Show, "nattskiftet")
    assert norwegian.translated == "no", "an all-speech track settles it"

    # Every subtitled programme has both columns, from its own file.
    for programme in rows(Programme, Programme.state == "subtitled"):
        assert programme.translated in ("no", "yes", "unknown")
        assert programme.language in (None, "nb", "nn")


def test_the_show_states_follow_k11(crawled):
    from db.models import Show

    assert one(Show, "nattskiftet").state == "sub"
    # `loftet` is the mockup's Expired show, but the stand-in starts
    # `loftet-1-2` available WITH subtitles so kvern can download them before
    # MOCKUP_WORLD expires it. One subtitled episode beats one expired one
    # (K11 rule 3), so until then the show is Subtitled — and that is the
    # route to the mockup's screen, not a disagreement with it.
    assert one(Show, "loftet").state == "sub"
    assert one(Show, "sommerhuset").state == "geo"
    assert one(Show, "fjord").state == "none"
    assert one(Show, "nordover").state == "soon", "all are upcoming"


def test_an_expired_programme_keeps_its_subtitles_when_it_had_them(kvern, nrk):
    """The stand-in starts `loftet-1-2` available with subtitles, exactly so
    this can be observed (spec "An expired programme keeps its subtitles",
    `MOCKUP_WORLD`)."""
    from db.models import Programme, Show

    crawler, clock = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    before = one(Programme, "loftet-1-2")
    assert before.state == "subtitled" and before.line_count > 0
    assert one(Show, "loftet").state == "sub"

    nrk.control(action="expire", program="loftet-1-2")
    # Past every spread date: `loftet` last aired in 2015, so K13 looks at it
    # on its monthly turn and not every night.
    clock.shift(days=32)
    start(check_requested_at=clock())
    crawler.step()

    after = one(Programme, "loftet-1-2")
    assert after.state == "expired"
    assert after.line_count == before.line_count, "the subtitles were dropped"
    assert paths.original_path("loftet-1-2").is_file()
    assert one(Show, "loftet").state == "exp", "K11: everything that aired has expired"


def test_lines_are_searchable_as_soon_as_a_programme_is_done(crawled, kvern):
    """K4 and the commit cadence of `runner._finish`: one document per cue,
    committed per programme, with the filters the search page uses."""
    from db.models import Programme
    from search.index_store import SearchIndex

    index = SearchIndex(kvern.index)
    assert index.ready()
    total = sum(p.line_count for p in rows(Programme, Programme.state == "subtitled"))
    assert index.num_docs() == total > 0

    found = _hits(kvern.index, "ikke")
    assert found, "a common Norwegian word found nothing"
    programmes = {prog for prog, _ in found}
    assert all(one(Programme, p).state == "subtitled" for p in programmes)


def test_the_crawler_writes_what_the_page_reads(crawled):
    from db.models import Setting

    settings_row = one(Setting, 1)
    assert settings_row.crawler_heartbeat_at is not None, "the mill would stand still"
    # `now_label` is cleared when the crawl runs out of work, which is what
    # puts the status line back to nothing rather than to a stale programme.
    assert settings_row.now_label is None


def test_the_history_has_one_run_with_capped_details(crawled):
    from crawl.runner import MAX_OK_ITEMS, SUMMARY_POSITION
    from db.models import Run, RunItem

    runs = rows(Run, Run.kind == "full")
    assert len(runs) == 1
    run = runs[0]
    assert run.status == "done" and run.finished_at is not None
    assert run.programmes_done == len(trimmed()["episodes"]) - _settled_in_catalogue()
    assert run.lines_added > 0

    items = rows(RunItem, RunItem.run_id == run.id)
    detail = [i for i in items if i.position != SUMMARY_POSITION]
    assert len(detail) <= MAX_OK_ITEMS + 25
    summary = [i for i in items if i.position == SUMMARY_POSITION]
    assert len(summary) == 1
    assert summary[0].label.endswith("more programmes")
    assert summary[0].value.endswith("lines")


def _settled_in_catalogue() -> int:
    """Episodes finished by the season listing alone, which therefore never
    become a unit of work of their own (design K5).

    `INITIAL_OVERRIDES` matters: `loftet-1-2` is written "exp" in the fixture
    but the stand-in serves it available with subtitles, so that kvern can
    download them before `MOCKUP_WORLD` expires it.
    """
    states = {
        e["id"]: INITIAL_OVERRIDES.get(e["id"], e["state"]) for e in trimmed()["episodes"]
    }
    return sum(1 for state in states.values() if state in ("geo", "exp", "soon"))


# --------------------------------------------------------------------------
# Surviving a kill (spec "Restart in the middle", acceptance 27)
# --------------------------------------------------------------------------


def snapshot():
    from db.models import Programme, Show

    return (
        sorted(
            (p.id, p.state, p.line_count, p.language, p.translated, p.subtitle_sha256)
            for p in rows(Programme)
        ),
        sorted((s.id, s.state, s.category_id, s.seasons_pending) for s in rows(Show)),
    )


def test_a_kill_at_any_point_neither_loses_nor_repeats_work(kvern, nrk):
    """Killed at eleven random instants and started again. The end state must
    equal an uninterrupted run's, and no subtitle file may be fetched twice —
    which is criterion 27, and the whole reason the files are written before
    the row and reused on resume.

    ONE `IndexWriter` ACROSS THE KILLS: Tantivy holds a directory lock that a
    real process death releases and this simulation cannot. Everything the
    kill is actually testing — the row, the files, the request log — is
    outside it.
    """
    from search.index_store import IndexWriter

    writer = IndexWriter(kvern.index)
    start()
    rng = random.Random(11)
    killed = 0
    while True:
        crawler, _ = build(nrk, kvern, index=writer)
        budget = rng.randint(1, 9)
        done = 0
        finished = False
        while done < budget:
            if crawler.step() is None:
                finished = True
                break
            done += 1
        if finished:
            break
        killed += 1
        assert killed < 200, "the crawl never finished"
    assert killed >= 10, "the test did not actually kill anything"

    interrupted = snapshot()
    fetched = subtitle_requests(nrk)
    assert len(fetched) == len(set(fetched)), (
        "a subtitle file was fetched twice across a kill: "
        f"{sorted({p for p in fetched if fetched.count(p) > 1})}"
    )

    # The same world, crawled without interruption.
    nrk.reset()
    import db.session as dbs
    from db.models import Base, Setting

    Base.metadata.drop_all(dbs.get_engine())
    Base.metadata.create_all(dbs.get_engine())
    with dbs.session_scope() as session:
        session.add(Setting(id=1))
    for leftover in list(paths.ORIGINALS_DIR.glob("*")) + list(paths.TRACKS_DIR.glob("*")):
        leftover.unlink()
    start()
    clean_crawler, _ = build(nrk, kvern, index=writer)
    run_until_idle(clean_crawler)

    assert snapshot() == interrupted


def test_a_resumed_programme_reuses_the_files_it_already_has(kvern, nrk):
    """The resume rule, isolated: a programme whose files are on disk but
    whose row never finished costs NO request."""
    from db.models import Programme
    from db.session import session_scope

    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)

    programme_id = "nattskiftet-4-7"
    assert paths.original_path(programme_id).is_file()
    with session_scope() as session:
        programme = session.get(Programme, programme_id)
        # Exactly what a kill between "the file is on disk" and "the row says
        # so" leaves behind: waiting, and never finished.
        programme.state = "waiting"
        programme.subtitle_fetched_at = None
        programme.last_checked_at = None
        lines_before = programme.line_count

    nrk.reset()
    crawler.do_programme(None, programme_id)
    assert nrk.log() == [], "the stored files were not reused"
    assert one(Programme, programme_id).state == "subtitled"
    assert one(Programme, programme_id).line_count == lines_before


# --------------------------------------------------------------------------
# The operator's own list (spec "Crawl order is the operator's own list")
# --------------------------------------------------------------------------


def _category_of(path: str, shows: dict) -> str | None:
    for show_id, category in shows.items():
        if show_id in path:
            return category
    return None


def test_reordering_mid_crawl_changes_what_is_next(kvern, nrk):
    """Criterion 30 and the spec's "the next programme fetched is from
    News"."""
    from db.models import Category, Programme, Show
    from db.session import session_scope

    crawler, _ = build(nrk, kvern)
    start()
    # Past the letters, the lists and the opening of every series, into the
    # downloads. By an event and not by a number of steps, which goes stale.
    while not any("/manifest/" in r["path"] for r in nrk.log()):
        assert crawler.step() is not None

    with session_scope() as session:
        shows = {s.id: s.category_id for s in session.scalars(select(Show))}
        lifestyle = [i for i, c in shows.items() if c == "lifestyle"]
        # There must be some left, or the next step proves nothing.
        assert session.scalar(select(func.count()).select_from(Show).where(
            Show.id.in_(lifestyle), Show.seasons_pending > 0)) or session.scalar(
            select(func.count()).select_from(Programme).where(
                Programme.show_id.in_(lifestyle), Programme.state == "waiting"))
        # "Move Lifestyle to the top of Order of download."
        for row in session.scalars(select(Category)):
            row.crawl_pos = -1 if row.id == "lifestyle" else row.crawl_pos + 10

    before = len(nrk.log())
    crawler.step()
    new = [r["path"] for r in nrk.log()[before:]]
    assert new, "nothing was fetched"
    assert any(_category_of(path, shows) == "lifestyle" for path in new), new


def test_switching_a_category_off_stops_downloading_it_and_keeps_its_lines(kvern, nrk):
    """Spec "Switched off for the crawl only": "no further sport is
    downloaded and the existing sport lines are still found"."""
    from db.models import Category, Programme, Show
    from db.session import session_scope
    from search.index_store import SearchIndex

    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    indexed_before = SearchIndex(kvern.index).num_docs()

    # Put every Lifestyle programme back to waiting and switch the category
    # off for download: nothing of it may be fetched again.
    with session_scope() as session:
        lifestyle = [s.id for s in session.scalars(select(Show).where(Show.category_id == "lifestyle"))]
        for programme in session.scalars(
            select(Programme).where(Programme.show_id.in_(lifestyle))
        ):
            programme.state = "waiting"
        session.get(Category, "lifestyle").crawl_on = False

    nrk.reset()
    assert run_until_idle(crawler) == 0, "work was done in a switched-off category"
    assert nrk.log() == []

    # And its lines are still in the index.
    assert SearchIndex(kvern.index).num_docs() == indexed_before


def test_a_check_re_asks_about_a_programme_that_had_no_subtitles(crawled, nrk):
    """The other half of the resume rule: a FINISHED "no subtitles" programme
    has no `subtitle_fetched_at` either, and must still be asked about again
    — subtitles are often added days after a broadcast."""
    from db.models import Programme

    crawler, clock = crawled
    none_ids = [p.id for p in rows(Programme, Programme.state == "none")]
    assert none_ids
    nrk.control(action="publish", program=none_ids[0])

    clock.shift(days=32)
    start(check_requested_at=clock())
    crawler.step()

    assert one(Programme, none_ids[0]).state == "subtitled"
    assert one(Programme, none_ids[0]).line_count > 0


def test_an_ignored_show_is_not_fetched_and_catches_up_afterwards(kvern, nrk):
    """Spec "Ignored shows are not fetched" and "Stop ignoring"."""
    from db.models import Programme, Show
    from db.session import session_scope

    crawler, clock = build(nrk, kvern)
    start()
    # Ignore before the crawl reaches it.
    for _ in range(40):
        crawler.step()
    with session_scope() as session:
        session.get(Show, "fjellgarden").ignored = True

    run_until_idle(crawler)
    with session_scope() as session:
        waiting = [
            p.id
            for p in session.scalars(
                select(Programme).where(Programme.show_id == "fjellgarden")
            )
        ]
    assert not any("/subtitles/fjellgarden" in path for path in subtitle_requests(nrk))

    # Stop ignoring: the next pass fetches what was missed.
    with session_scope() as session:
        session.get(Show, "fjellgarden").ignored = False
    run_until_idle(crawler)
    assert any("/subtitles/fjellgarden" in path for path in subtitle_requests(nrk))
    for programme_id in waiting:
        assert one(Programme, programme_id).state != "waiting"


# --------------------------------------------------------------------------
# 429 (spec "NRK asks to slow down", criterion 31)
# --------------------------------------------------------------------------


def test_a_429_writes_the_pause_and_the_history_row(kvern, nrk):
    from db.models import Run, Setting

    state = {"until": None}

    def read_state():
        return 100_000.0, state["until"]

    crawler, clock = build(nrk, kvern, state=read_state)
    start()
    nrk.control(action="throttle", count=1, retry_after=0)
    crawler.step()

    settings_row = one(Setting, 1)
    assert settings_row.throttled_until is not None
    # `as_utc` because SQLite hands a naive datetime back where Postgres hands
    # an aware one — the same normalisation `read_wanted` does before the
    # crawler itself ever compares one.
    assert as_utc(settings_row.throttled_until) > datetime.now(timezone.utc) - timedelta(seconds=5)

    throttles = rows(Run, Run.kind == "throttle")
    assert len(throttles) == 1
    assert "slow down" in throttles[0].note
    assert throttles[0].status == "done"
    assert throttles[0].detail["seconds"] == 0


def test_the_loop_does_nothing_while_the_throttle_lasts(kvern, nrk):
    from db.session import session_scope
    from settings import get_settings

    crawler, clock = build(nrk, kvern)
    start()
    crawler.step()
    with session_scope() as session:
        get_settings(session).throttled_until = clock() + timedelta(seconds=600)

    before = len(nrk.log())
    for _ in range(5):
        assert crawler.step() is None
    assert len(nrk.log()) == before


# --------------------------------------------------------------------------
# Checks (spec "Nightly checks find what changed", design K13)
# --------------------------------------------------------------------------


def test_a_new_episode_is_found_counted_and_searchable(crawled, kvern, nrk):
    from db.models import Programme, Run
    from search.index_store import SearchIndex

    crawler, clock = crawled
    before_docs = SearchIndex(kvern.index).num_docs()
    # On a show with UPCOMING episodes, which design K13 checks every night
    # — a 2022 series waits for its turn in the monthly spread instead, and
    # `test_norway_only_shows_are_rechecked...` is that half.
    nrk.control(
        action="publish",
        program="nordover-1-3",
        show="nordover",
        seasonNumber=1,
        episodeNumber=3,
        lines=[{"ms": 1000, "t": "En helt ny replikk."}, {"ms": 5000, "t": "Og enda en."}],
    )

    clock.shift(days=1)
    start(check_requested_at=clock())
    label = crawler.step()
    assert label and "check" in label

    programme = one(Programme, "nordover-1-3")
    assert programme is not None and programme.state == "subtitled"
    assert programme.line_count == 2
    assert SearchIndex(kvern.index).num_docs() == before_docs + 2

    check = rows(Run, Run.kind == "manual")[-1]
    assert check.lines_added >= 2
    assert check.status == "done" and check.finished_at is not None


def test_a_check_runs_while_a_crawl_is_unfinished_and_the_crawl_continues(kvern, nrk):
    """Spec: "A check SHALL run even while a full crawl is unfinished, which
    then continues"."""
    from db.models import Run

    crawler, clock = build(nrk, kvern)
    start()
    for _ in range(45):
        crawler.step()
    full = rows(Run, Run.kind == "full")[0]
    assert full.status == "running"

    start(check_requested_at=clock())
    crawler.step()
    assert rows(Run, Run.kind == "manual"), "the check did not run"
    assert one(Run, full.id).status == "running", "the check closed the crawl"

    run_until_idle(crawler)
    assert one(Run, full.id).status == "done"


def test_the_nightly_check_runs_at_its_time_and_only_once(kvern, nrk):
    from crawl import checks
    from crawl.runner import read_wanted
    from db.models import Run
    from db.session import session_scope

    crawler, clock = build(nrk, kvern)
    start()
    run_until_idle(crawler)

    def due():
        with session_scope() as session:
            return checks.nightly_due(crawler, read_wanted(session, clock()))

    def at_local(hour, minute=0, **shift):
        """`nightly_time` is the OPERATOR'S clock, not UTC — "03:00" on the
        settings page means three in the morning where they are. The test
        clock is UTC, so the hours it wants are written in local time and
        converted, exactly as `nightly_due` does in the other direction."""
        local = (clock.at + timedelta(**shift)).astimezone()
        local = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        return local.astimezone(timezone.utc)

    clock.at = at_local(2, 0, days=1)
    assert not due(), "before the set time"

    clock.at = at_local(3, 5)
    assert due()
    crawler.step()
    assert len(rows(Run, Run.kind == "nightly")) == 1
    assert not due(), "the same night twice"

    clock.shift(days=1)
    assert due(), "the next night"


def test_the_nightly_switch_turns_it_off(kvern, nrk):
    from crawl import checks
    from crawl.runner import read_wanted
    from db.session import session_scope

    crawler, clock = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    clock.at = clock.at.replace(hour=3, minute=5) + timedelta(days=1)

    start(nightly=False)
    with session_scope() as session:
        assert not checks.nightly_due(crawler, read_wanted(session, clock()))


def test_every_show_is_due_within_thirty_one_days(crawled):
    """Design K13's spread, as a property of the rows rather than of a
    schedule: `next_check_at` is seeded when a show is read, so a thirty-first
    of the catalogue is due on any given night."""
    from crawl.runner import SPREAD_DAYS
    from db.models import Show

    shows = rows(Show)
    assert shows
    crawler, clock = crawled
    for show in shows:
        assert show.next_check_at is not None, show.id
        assert as_utc(show.next_check_at) <= clock() + timedelta(days=SPREAD_DAYS)


def test_norway_only_shows_are_rechecked_and_can_become_subtitled(crawled, kvern, nrk):
    """Spec "Norway-only shows are rechecked" and acceptance 24's other half:
    "When the stand-in now offers subtitles, the row becomes subtitled and
    its lines are searchable"."""
    from db.models import Programme, Show

    crawler, clock = crawled
    assert one(Show, "sommerhuset").state == "geo"
    blocked = [p.id for p in rows(Programme, Programme.state == "geo")]
    assert blocked

    nrk.control(action="publish", program=blocked[0])
    clock.shift(days=32)  # past every spread date
    start(check_requested_at=clock())
    crawler.step()

    assert one(Programme, blocked[0]).state == "subtitled"
    assert one(Programme, blocked[0]).line_count > 0
    assert one(Show, "sommerhuset").state == "sub"
    for show in rows(Show):
        assert as_utc(show.last_checked_at) >= clock() - timedelta(minutes=1), show.id


def test_the_monthly_recheck_can_be_switched_off(crawled, nrk):
    from crawl import checks
    from crawl.runner import read_wanted
    from db.session import session_scope

    crawler, clock = crawled
    clock.shift(days=32)
    with session_scope() as session:
        wanted = read_wanted(session, clock())
        wanted.recheck_month = False
        due_without = set(checks._due_shows(crawler, wanted, clock()))
        wanted.recheck_month = True
        due_with = set(checks._due_shows(crawler, wanted, clock()))
    assert "sommerhuset" in due_with
    assert "sommerhuset" not in due_without


def test_corrected_subtitles_replace_the_older_version_after_a_week(crawled, kvern, nrk):
    """Spec "Corrected subtitles", design K13's week-later refetch."""
    from db.models import Programme
    from search.index_store import SearchIndex

    crawler, clock = crawled
    programme_id = "nattskiftet-4-7"
    before = one(Programme, programme_id)
    assert before.refetch_after is not None, "the first fetch did not arm the refetch"
    docs_before = SearchIndex(kvern.index).num_docs()

    nrk.control(
        action="replace",
        program=programme_id,
        lines=[{"ms": 1000, "t": "Rettet tekst, versjon to."}],
    )
    clock.shift(days=8)
    # Every programme fetched by the crawl is due at once; they are taken one
    # per step, oldest first.
    run_until_idle(crawler)

    after = one(Programme, programme_id)
    assert after.line_count == 1
    assert after.subtitle_sha256 != before.subtitle_sha256
    assert SearchIndex(kvern.index).num_docs() == docs_before - before.line_count + 1


def test_the_week_later_refetch_can_be_switched_off(crawled):
    from crawl import checks
    from crawl.runner import read_wanted
    from db.session import session_scope

    crawler, clock = crawled
    clock.shift(days=8)
    with session_scope() as session:
        wanted = read_wanted(session, clock())
        wanted.reread_week = False
        assert checks.next_refetch(crawler, wanted) is None


def test_an_unchanged_refetch_does_not_rearm_itself(crawled, nrk):
    from db.models import Programme

    crawler, clock = crawled
    clock.shift(days=8)
    while crawler.step() is not None:
        pass
    for programme in rows(Programme, Programme.state == "subtitled"):
        assert programme.refetch_after is None, programme.id


# --------------------------------------------------------------------------
# "Check again" (acceptance 24, spec "Geo blocks are respected")
# --------------------------------------------------------------------------


def test_check_again_on_a_blocked_episode_costs_one_ordinary_request(crawled, nrk):
    """Spec: "one ordinary request is made and the answer reads 'Still
    Norway only'"."""
    from db.models import Programme, Run
    from db.session import session_scope

    crawler, clock = crawled
    blocked = rows(Programme, Programme.state == "geo")[0].id
    nrk.reset()
    with session_scope() as session:
        session.get(Programme, blocked).recheck_requested_at = clock()

    assert crawler.step() is not None
    log = nrk.log()
    assert len(log) == 1, log
    assert log[0]["path"] == f"/playback/manifest/program/{blocked}"

    programme = one(Programme, blocked)
    assert programme.state == "geo"
    assert programme.recheck_requested_at is None, "the page would spin for ever"
    assert programme.recheck_result is None, "api/catalogue_api.py says 'Still Norway only'"
    assert rows(Run, Run.kind == "recheck")


def test_check_again_reports_a_change_in_its_own_words(crawled, nrk):
    from db.models import Programme
    from db.session import session_scope

    crawler, clock = crawled
    blocked = rows(Programme, Programme.state == "geo")[0].id
    nrk.control(action="publish", program=blocked)
    with session_scope() as session:
        session.get(Programme, blocked).recheck_requested_at = clock()
    crawler.step()

    programme = one(Programme, blocked)
    assert programme.state == "subtitled"
    assert programme.recheck_result.startswith("Subtitles found")


def test_check_again_is_served_before_the_crawl(kvern, nrk):
    """It is the one thing a human is watching, so it goes first."""
    from db.models import Programme
    from db.session import session_scope

    crawler, clock = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    with session_scope() as session:
        session.get(Programme, "nattskiftet-4-7").state = "waiting"
        session.get(Programme, "nattskiftet-4-9").recheck_requested_at = clock()
    nrk.reset()
    crawler.step()
    assert all("nattskiftet-4-9" in r["path"] for r in nrk.log()), nrk.log()


# --------------------------------------------------------------------------
# Failures (spec "Failures are visible and can be retried")
# --------------------------------------------------------------------------


def test_an_unexpected_answer_stores_nothing_and_records_the_reason(kvern, nrk):
    """Spec "Unexpected answer": "nothing is stored from it, and the failure
    is recorded with that reason"."""
    from db.models import Programme, RunItem

    nrk.control(action="fail", target="/subtitles/nattskiftet-4-7.vtt", mode="shape", count=9)
    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)

    programme = one(Programme, "nattskiftet-4-7")
    assert programme.state == "failed"
    assert programme.line_count == 0
    assert programme.fail_reason
    assert programme.fail_count >= 1
    assert not paths.original_path("nattskiftet-4-7").is_file()

    failures = rows(RunItem, RunItem.kind == "fail")
    assert any(i.programme_id == "nattskiftet-4-7" for i in failures)


def test_an_empty_subtitle_file_is_a_failure_and_never_no_subtitles(kvern, nrk):
    """The failure that reads most like a success."""
    from db.models import Programme

    nrk.control(action="fail", target="/subtitles/nattskiftet-4-7.vtt", mode="empty", count=9)
    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)

    programme = one(Programme, "nattskiftet-4-7")
    assert programme.state == "failed"
    assert "empty" in programme.fail_reason


def test_try_failed_again_repairs_the_run_it_points_at(kvern, nrk):
    """Spec "Retry succeeds": "the row no longer shows '2 failed' and the
    lines are counted"."""
    from db.models import Programme, Run, RunItem

    for programme_id in ("nattskiftet-4-7", "nattskiftet-4-9"):
        nrk.control(action="fail", target=f"/subtitles/{programme_id}.vtt",
                    mode="error", count=2)
    crawler, clock = build(nrk, kvern)
    start()
    run_until_idle(crawler)

    full = rows(Run, Run.kind == "full")[0]
    assert full.failures == 2
    assert len(rows(RunItem, RunItem.run_id == full.id, RunItem.kind == "fail")) == 2
    lines_before = full.lines_added

    start(retry_requested_run=full.id)
    assert "2 of 2 fixed" in crawler.step()

    repaired = one(Run, full.id)
    assert repaired.failures == 0, "the row still shows failures"
    assert repaired.lines_added > lines_before, "the lines were not counted"
    assert rows(RunItem, RunItem.run_id == full.id, RunItem.kind == "fail") == []
    for programme_id in ("nattskiftet-4-7", "nattskiftet-4-9"):
        assert one(Programme, programme_id).state == "subtitled"


def test_a_transient_error_is_retried_once_inside_one_programme(kvern, nrk):
    """The client's own single retry: the programme succeeds and never
    reaches the history as a failure."""
    from db.models import Programme, Run

    nrk.control(action="fail", target="/subtitles/nattskiftet-4-7.vtt",
                mode="error", count=1)
    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)

    assert one(Programme, "nattskiftet-4-7").state == "subtitled"
    assert rows(Run, Run.kind == "full")[0].failures == 0
    attempts = [r for r in nrk.log() if r["path"] == "/subtitles/nattskiftet-4-7.vtt"]
    assert [r["status"] for r in attempts] == [500, 200]


# --------------------------------------------------------------------------
# The trial (spec "A small trial can run before the full crawl")
# --------------------------------------------------------------------------


def test_a_trial_crawls_n_programmes_spread_over_the_categories(kvern, nrk):
    from db.models import Programme, Run
    from db.session import session_scope

    crawler, clock = build(nrk, kvern)
    start(trial_requested=6)
    for _ in range(400):
        if crawler.step() is None:
            break
        with session_scope() as session:
            from settings import get_settings

            if get_settings(session).trial_requested is None:
                break

    trial = rows(Run, Run.kind == "trial")[0]
    assert trial.status == "done"
    assert trial.detail["programmes"] == 6
    counted = trial.detail["sub"] + trial.detail["none"] + trial.detail["geo"]
    assert counted >= 1
    assert trial.note and "subtitled" in trial.note
    from db.models import RunItem

    top = min(rows(RunItem, RunItem.run_id == trial.id), key=lambda i: i.position)
    assert (top.label, top.value) == ("Trial result", trial.note)

    # Spread: the finished programmes are not all from one category.
    with session_scope() as session:
        from db.models import Show

        done = session.execute(
            select(Show.category_id, func.count())
            .join(Programme, Programme.show_id == Show.id)
            .where(Programme.last_run_id == trial.id)
            .group_by(Show.category_id)
        ).all()
    assert len(done) >= 2, done

    # "The full crawl later skips those programmes": their state is no longer
    # waiting, which is the whole mechanism.
    finished = {p.id for p in rows(Programme) if p.state != "waiting"}
    assert finished
    start(trial_requested=None)
    nrk.reset()
    run_until_idle(crawler)
    for path in subtitle_requests(nrk):
        assert not any(p in path for p in finished if one(Programme, p).last_run_id == trial.id)


def add_unread_shows(count):
    """Series NRK's listing would name but nobody has read, sorted first."""
    from db.models import Category, Show
    from db.session import session_scope

    with session_scope() as session:
        cats = [c.id for c in session.scalars(select(Category))]
        for cat in cats:
            for i in range(count):
                session.add(Show(id=f"0-{cat}-{i:03}", title=f"{cat} {i}", kind="series",
                                 category_id=cat))
        return len(cats)


def test_a_trial_samples_shows_instead_of_reading_the_catalogue(kvern, nrk):
    """It read every show of a category before its first programme: hours of
    show pages against the real NRK. The stand-in is too small to show it, so
    the catalogue is padded here."""
    from crawl.checks import TRIAL_SHOWS
    from db.models import Run, Show

    crawler, _ = build(nrk, kvern)
    start(running=False, trial_requested=4)
    while not (full := rows(Run, Run.kind == "full")) or not (full[0].detail or {}).get("all_titles"):
        crawler.step()
    cats = add_unread_shows(60)
    for _ in range(400):
        if crawler.step() is None:
            break
    trial = rows(Run, Run.kind == "trial")[0]
    assert trial.status == "done" and trial.programmes_done == 4
    read = rows(Show, Show.id.like("0-%"), Show.last_checked_at.isnot(None))
    # The padding does not exist at the stand-in, so a category may have to
    # read on past it to find a programme; without the cap it is all of them.
    assert len(read) < cats * 60, len(read)
    assert TRIAL_SHOWS < 60


def test_a_stopped_trial_closes_its_row_and_makes_no_more_requests(kvern, nrk):
    from db.models import Run

    crawler, _ = build(nrk, kvern)
    start(running=False, trial_requested=50)
    while not rows(Run, Run.kind == "trial", Run.programmes_done >= 2):
        assert crawler.step() is not None
    before = len(nrk.log())

    start(running=False, trial_requested=None)  # Stop trial
    for _ in range(3):
        assert crawler.step() is None
    assert len(nrk.log()) == before
    trial = rows(Run, Run.kind == "trial")[0]
    assert trial.status == "stopped" and trial.finished_at is not None
    assert "subtitled" in trial.note


def test_an_unreadable_title_list_stops_the_trial_and_says_why(kvern, nrk, monkeypatch):
    """The operator's first trial, 2026-12-23: the same request every ten
    seconds for ever, and nothing on the page."""
    from db.models import Run, RunItem, Setting
    from nrk import shapes

    crawler, _ = build(nrk, kvern)
    start(running=False, trial_requested=5)

    def unreadable(letter):
        raise shapes.ShapeError("title listing is not an array: it has error")

    monkeypatch.setattr(crawler.client, "letter", unreadable)
    assert "stopped" in crawler.step()
    assert crawler.step() is None
    trial = rows(Run, Run.kind == "trial")[0]
    assert (trial.status, trial.failures) == ("failed", 1)
    assert "it has error" in rows(RunItem, RunItem.run_id == trial.id)[0].value
    assert rows(Setting)[0].trial_requested is None


def test_a_letter_nrk_does_not_know_is_skipped(kvern, nrk, monkeypatch):
    from db.models import Run
    from nrk.client import FetchError

    crawler, _ = build(nrk, kvern)
    start(running=False, trial_requested=3)
    real = crawler.client.letter

    def letter(key):
        if key == "q":
            raise FetchError("NRK answered 404", status=404)
        return real(key)

    monkeypatch.setattr(crawler.client, "letter", letter)
    run_until_idle(crawler)
    assert rows(Run, Run.kind == "trial")[0].status == "done"


def test_the_catalogue_does_not_ask_for_a_digit_bucket(kvern, nrk):
    """NRK answers "0-9" with a 500, which stopped the second trial."""
    crawler, _ = build(nrk, kvern)
    start(running=False, trial_requested=2)
    run_until_idle(crawler)
    letters = [r["path"] for r in nrk.log() if "/letters/" in r["path"]]
    assert len(letters) == 29 and not any("0-9" in path for path in letters)


def test_a_trial_stopped_at_the_digit_bucket_continues_after_it(kvern, nrk):
    """The state the VPS is in: 29 letters read, "0-9" not, trial closed."""
    from db.models import Run
    from db.session import session_scope
    from nrk import shapes

    crawler, _ = build(nrk, kvern)
    start(running=False, trial_requested=2)
    for _ in shapes.LETTER_KEYS:
        crawler.step()
    start(running=False, trial_requested=None)
    crawler.step()
    nrk.reset()
    start(running=False, trial_requested=2)
    run_until_idle(crawler)
    assert not any("/letters/" in r["path"] for r in nrk.log())
    assert sorted(r.status for r in rows(Run, Run.kind == "trial")) == ["done", "stopped"]
    with session_scope() as session:
        assert session.scalar(select(func.count()).select_from(Run).where(Run.kind == "full")) == 1


def test_a_restart_asks_again_for_category_lists_it_could_not_read(kvern, monkeypatch):
    """The VPS after the third trial: letters read, categories "gone", every
    unread title under Other, and a digit title in no letter at all."""
    from db.models import Programme, Run, Show
    from nrk import shapes

    world = trimmed()
    world["shows"] = [{**s, "title": "71 fjorder"} if s["id"] == "fjord" else s
                      for s in world["shows"]]
    # Read almost nothing, or this small world has no unread title left.
    monkeypatch.setattr("crawl.checks.TRIAL_SHOWS", 0.2)

    def unreadable():
        raise shapes.ShapeError("category listing has no categories array: it is a list")

    with StandIn(fixture=world) as nrk:
        crawler, _ = build(nrk, kvern)
        start(running=False, trial_requested=3)
        monkeypatch.setattr(crawler.client, "categories", unreadable)
        run_until_idle(crawler)
        assert rows(Run, Run.kind == "full")[0].detail["cats"] == "gone"
        assert rows(Show, Show.category_id == "other")
        assert one(Show, "fjord") is None
        crawler.close()

        again, _ = build(nrk, kvern)
        again.adopt()
        nrk.reset()
        start()
        run_until_idle(again)
        paths_ = [r["path"] for r in nrk.log()]
    assert one(Show, "fjord").title == "71 fjorder"
    assert paths_.count("/medium/tv/categories") == 1
    assert not any("/letters/" in p for p in paths_)
    assert not rows(Show, Show.category_id == "other")
    assert not rows(Programme, Programme.state.in_(("waiting", "failed")))


def right_categories():
    from standin.server import category_id

    return {s["id"]: category_id(s["cat"]) for s in trimmed()["shows"] if s["id"] != "vinteren"}


def test_the_category_listing_is_read_once_and_sets_no_category(kvern, nrk):
    from db.models import Show

    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    listings = [r["path"] for r in nrk.log() if "/categories/" in r["path"]]
    assert len(listings) == 1
    got = {s.id: s.category_id for s in rows(Show)}
    assert {k: got[k] for k in right_categories()} == right_categories()


def test_series_are_opened_before_anything_is_downloaded(kvern, nrk):
    """Or the operator's download order has nothing to act on."""
    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    asked = [r["path"] for r in nrk.log()]
    opened = [i for i, p in enumerate(asked) if re.fullmatch("/tv/catalog/series/[^/]+", p)]
    assert max(opened) < min(i for i, p in enumerate(asked) if "/manifest/" in p)


def test_wrong_categories_are_repaired_at_boot_without_losing_subtitles(kvern, nrk):
    """The VPS on 2026-12-23: every show moved into one category."""
    from db.models import Category, Programme, Run, Show
    from db.session import session_scope
    from search.index_store import SearchIndex

    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    crawler.close()
    # `run_until_idle` closed the run; the numbers to come back to:
    before = {p.id: (p.state, p.line_count, p.language, p.translated, p.subtitle_sha256)
              for p in rows(Programme)}
    docs = SearchIndex(kvern.index).num_docs()
    with session_scope() as session:
        for show in session.scalars(select(Show)):
            show.category_id = "culture"
        full = session.scalar(select(Run).where(Run.kind == "full"))
        full.detail = {"letters": full.detail["letters"], "cats": ["culture"]}
        session.get(Category, "other").crawl_pos = -1

    again, _ = build(nrk, kvern)
    again.adopt()
    assert {s.category_id for s in rows(Show)} == {"other"}
    assert max(rows(Category), key=lambda c: c.crawl_pos).id == "other"
    nrk.reset()
    again.adopt()  # a second restart must not start over
    run_until_idle(again)

    got = {s.id: s.category_id for s in rows(Show)}
    assert {k: got[k] for k in right_categories()} == right_categories()
    assert "other" not in got.values()
    assert {p.id: (p.state, p.line_count, p.language, p.translated, p.subtitle_sha256)
            for p in rows(Programme)} == before
    assert SearchIndex(kvern.index).num_docs() == docs
    asked = [r["path"] for r in nrk.log()]
    assert not any("/subtitles/" in p or "/medium/" in p for p in asked), asked
    # Opening a series again asks once more about the episodes that had no
    # subtitles, as every check does; never about one kvern holds.
    held = {i for i, row in before.items() if row[1]}
    assert not any(p.rsplit("/", 1)[-1] in held for p in asked if "/manifest/" in p)


def test_checking_a_single_programme_again_keeps_its_lines(kvern):
    from db.models import Programme, Show

    world = trimmed()
    lines = next(e["lines"] for e in world["episodes"] if e["lines"])
    world["episodes"] = [{**e, "state": "sub", "lines": lines} if e["show"] == "vinteren" else e
                         for e in world["episodes"]]
    with StandIn(fixture=world) as nrk:
        crawler, _ = build(nrk, kvern)
        start()
        run_until_idle(crawler)
        single = {s.id for s in rows(Show, Show.kind == "program")}
        held = rows(Programme, Programme.show_id.in_(single), Programme.line_count > 0)[0]
        crawler.do_programme(None, held.id, force=True)
        after = one(Programme, held.id)
    assert (after.state, after.line_count) == ("subtitled", held.line_count)


def test_a_new_single_programme_without_a_category_is_fetched(kvern, nrk):
    """The nightly check stored it with none, and nothing without a category
    is ever fetched."""
    from crawl.checks import _read_titles
    from db.models import Programme, Show
    from db.session import session_scope

    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    with session_scope() as session:
        for programme in session.scalars(select(Programme).join(Show).where(Show.kind == "program")):
            session.delete(programme)
        session.flush()
        for show in session.scalars(select(Show).where(Show.kind == "program")):
            session.delete(show)
    assert _read_titles(crawler, None) > 0
    assert all(s.category_id for s in rows(Show))


def test_a_trial_without_category_lists_still_samples(kvern, nrk, monkeypatch):
    from db.models import Run
    from nrk.client import FetchError

    crawler, _ = build(nrk, kvern)
    start(running=False, trial_requested=6)

    def gone():
        raise FetchError("NRK answered 404", status=404)

    monkeypatch.setattr(crawler.client, "categories", gone)
    run_until_idle(crawler)
    trial = rows(Run, Run.kind == "trial")[0]
    assert (trial.status, trial.programmes_done) == ("done", 6)


def test_a_restart_continues_the_trial(kvern, nrk):
    from db.models import Run

    crawler, _ = build(nrk, kvern)
    start(running=False, trial_requested=5)
    while not rows(Run, Run.kind == "trial", Run.programmes_done >= 2):
        assert crawler.step() is not None
    crawler.close()

    again, _ = build(nrk, kvern)
    again.adopt()
    run_until_idle(again)
    trials = rows(Run, Run.kind == "trial")
    assert [(r.status, r.programmes_done) for r in trials] == [("done", 5)]


# --------------------------------------------------------------------------
# The map of the crawl, on real rows (design K12)
# --------------------------------------------------------------------------


def test_squares_appear_per_hundred_finished_programmes(kvern, nrk):
    """`crawl/field.py` is tested on its own in `test_states.py`; this is the
    other half — that the crawler feeds it the category's real counts."""
    from db.models import Category, Programme, Show
    from db.session import session_scope

    crawler, _ = build(nrk, kvern)
    with session_scope() as session:
        session.add(Category(id="drama", name="Drama", search_pos=0, crawl_pos=0))
        session.add(Show(id="many", title="Many", category_id="drama", state="sub"))
        session.flush()
        for i in range(250):
            session.add(
                Programme(
                    id=f"many-{i}",
                    show_id="many",
                    state="subtitled" if i % 10 < 6 else "none",
                    line_count=10 if i % 10 < 6 else 0,
                )
            )

    with session_scope() as session:
        show = session.get(Show, "many")
        crawler._grow_field(session, show, force=True)

    cells = one(Category, "drama").cells
    assert len(cells) == 2
    assert cells.count("s") >= 1, cells


# --------------------------------------------------------------------------
# The category fallback (design K5)
# --------------------------------------------------------------------------


def test_when_the_category_endpoint_is_gone_titles_wait_under_other(kvern, nrk):
    """Design K5's fallback, and "only the order of the first hours is
    affected": the crawl still finishes and every title still gets a real
    category from its series answer."""
    from db.models import Category, Run, Show

    nrk.control(action="fail", target="/medium/tv/categories", mode="error", count=99)
    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)

    other = one(Category, "other")
    assert other is not None and other.name == "Other"
    full = rows(Run, Run.kind == "full")[0]
    assert full.detail["cats"] == "gone"

    # Pass 3 then supplies the real categories from the series answers.
    for show in rows(Show, Show.kind == "series"):
        assert show.category_id not in (None, "other"), show.id


def test_a_category_nrk_adds_later_lands_at_the_bottom_switched_on(kvern, nrk):
    """Spec "New category"."""
    from db.models import Category
    from db.session import session_scope

    crawler, _ = build(nrk, kvern)
    start()
    run_until_idle(crawler)
    before = {c.id: (c.search_pos, c.crawl_pos) for c in rows(Category)}

    with session_scope() as session:
        crawler._upsert_categories(session, [("nyhet", "Nyhet")])

    new = one(Category, "nyhet")
    assert new.search_on and new.crawl_on
    assert new.search_pos > max(p[0] for p in before.values())
    assert new.crawl_pos > max(p[1] for p in before.values())


# --------------------------------------------------------------------------
# Rebuilding the index (spec "The search index can be rebuilt offline")
# --------------------------------------------------------------------------


def _hits(index_dir, word):
    import tantivy

    from search import schema as S
    from search.index_store import SearchIndex

    index = SearchIndex(Path(index_dir))
    searcher = index.searcher()
    if searcher is None:
        return []
    schema = index.schema()
    query = tantivy.Query.term_query(schema, S.TEXT, word)
    return sorted(
        (searcher.doc(a).to_dict()[S.PROG][0], searcher.doc(a).to_dict()[S.LINE][0])
        for _, a in searcher.search(query, 500).hits
    )


def test_a_rebuild_gives_the_same_results_and_answers_throughout(crawled, kvern):
    """Spec: "the same query gives the same results before and after, and
    searching works during". No request to NRK: the stand-in's log is empty
    for the whole rebuild."""
    import scripts.rebuild_index as rebuild

    crawler, _ = crawled
    crawler.index.close()

    word = "ikke"
    before = _hits(kvern.index, word)
    assert before, "nothing to compare"

    during: list = []
    stop = threading.Event()

    def keep_searching():
        while not stop.is_set():
            during.append(len(_hits(kvern.index, word)))
            time.sleep(0.01)

    reader = threading.Thread(target=keep_searching, daemon=True)
    reader.start()
    try:
        result = rebuild.run(log=lambda m: None)
    finally:
        stop.set()
        reader.join(timeout=5)

    assert result["programmes"] > 0 and result["lines"] > 0
    assert result["missing"] == 0 and result["unreadable"] == 0
    assert during, "the reader never ran"
    # Never a WRONG answer. `index_store.swap_in` moves the old index aside
    # and the new one into place with two `os.replace` calls, so there is a
    # sub-millisecond window in which the directory does not exist and a
    # reader sees "nothing to search yet"; one such sample is that window,
    # more than one is a defect.
    assert set(during) <= {0, len(before)}, sorted(set(during))
    assert during.count(0) <= 1, f"search was unavailable for {during.count(0)} samples"
    assert _hits(kvern.index, word) == before


def test_a_rebuild_makes_no_request_to_nrk(crawled, kvern, nrk):
    import scripts.rebuild_index as rebuild

    crawler, _ = crawled
    crawler.index.close()
    nrk.reset()
    rebuild.run(log=lambda m: None)
    assert nrk.log() == []
    # And the one guarantee the module docstring makes about itself.
    source = (ROOT / "scripts" / "rebuild_index.py").read_text(encoding="utf-8")
    assert "import requests" not in source
    assert "nrk.client" not in source


# --------------------------------------------------------------------------
# The entrypoint (`python -m scripts.crawler`)
# --------------------------------------------------------------------------


def _free_port() -> int:
    import socket

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.mark.parametrize("database", ["down", "up"])
def test_the_entrypoint_binds_its_health_port_before_the_schema(tmp_path, database, kvern):
    """D157 in the crawler's shape: with the database unreachable the process
    must still bind 5060 and report DEGRADED — not die before binding
    anything and be turned into a crash loop by `restart: unless-stopped`."""
    import urllib.error
    import urllib.request

    if database == "up":
        # `upgrade_head` is a real `alembic upgrade head`, so the database it
        # is pointed at must be EMPTY — including alembic's own version
        # table, which is not in `Base.metadata` and would otherwise make a
        # second run of this test skip the migration and find no tables.
        import db.session as dbs
        from sqlalchemy import text

        from db.models import Base

        Base.metadata.drop_all(dbs.get_engine())
        with dbs.get_engine().begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS alembic_version"))

    port = _free_port()
    env = dict(os.environ)
    env.update(
        {
            "PYTHONPATH": f"{ROOT}:{ROOT.parent / 'libs'}",
            # `alembic` is a console script in the venv, and `upgrade_head`
            # runs it as a subprocess.
            "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ.get('PATH', '')}",
            "KVERN_CRAWLER_PORT": str(port),
            "KVERN_DATA_DIR": str(tmp_path / "data"),
            # A base URL that resolves nowhere: this test is about booting,
            # and the crawl is not started anyway.
            "KVERN_NRK_BASE": "http://127.0.0.1:9",
            "DATABASE_URL": kvern.url if database == "up"
            else "postgresql+psycopg2://nobody:nobody@127.0.0.1:1/none",
        }
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "scripts.crawler"],
        cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    try:
        body, status = None, None
        for _ in range(100):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/_health", timeout=2) as r:
                    status, body = r.status, json.loads(r.read())
                break
            except urllib.error.HTTPError as exc:
                status, body = exc.code, json.loads(exc.read())
                break
            except (urllib.error.URLError, OSError):
                time.sleep(0.1)
        assert body is not None, "the health port never answered"
        assert body["service"] == "kvern-crawler"
        assert body["alive"] is True
        if database == "up":
            # The schema may still be coming up; wait for it rather than
            # racing it.
            for _ in range(100):
                try:
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/_health", timeout=2
                    ) as r:
                        status, body = r.status, json.loads(r.read())
                    if body["db"]:
                        break
                except urllib.error.HTTPError as exc:
                    status, body = exc.code, json.loads(exc.read())
                time.sleep(0.1)
            assert body["db"] is True and status == 200
        else:
            assert body["db"] is False and status == 503
            assert "degraded" in body["detail"].lower()

        # And it stops on SIGTERM rather than being killed.
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=30) == 0
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)


# --------------------------------------------------------------------------
# The whole mockup world, end to end
# --------------------------------------------------------------------------


def test_the_mockup_world_crawls_and_the_check_records_the_expiry(kvern, nrk_full):
    """`MOCKUP_WORLD`'s first three steps — crawl, expire `loftet-1-2`, check
    — on the stand-in's full catalogue. The fourth step is an ignore through
    kvern's own API, which is not this file's to press.
    """
    from db.models import Programme, Run, Show
    from standin import MOCKUP_WORLD

    crawler, clock = build(nrk_full, kvern)
    start()
    steps = run_until_idle(crawler)
    assert steps > 50

    shows = {s.id: s for s in rows(Show)}
    assert len(shows) >= 21
    assert shows["havnegata"].state == "geo"
    assert shows["nordover"].state == "soon"
    assert shows["loftet"].state == "sub", "one episode is still readable"
    assert shows["fjellgarden"].language == "nn"
    assert shows["havet"].translated == "yes"

    assert len(subtitle_requests(nrk_full)) == len(set(subtitle_requests(nrk_full)))

    # Step 2 and 3 of MOCKUP_WORLD.
    expire = MOCKUP_WORLD[1]
    assert expire["do"] == "control"
    nrk_full.step(expire)
    clock.shift(days=32)  # `loftet` last aired in 2015: its monthly turn
    start(check_requested_at=clock())
    crawler.step()

    expired = one(Programme, "loftet-1-2")
    assert expired.state == "expired" and expired.line_count > 0
    assert one(Show, "loftet").state == "exp", "everything that aired has expired"
    assert rows(Run, Run.kind == "manual")
