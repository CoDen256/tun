"""
The yearly archives, the restore, and kvern's place in the daily dump
(spec `kvern-archive`, acceptance criteria 36, 37 and 38).

EVERY ASSERTION HERE LOOKS AT THE FILES AND THE DATABASE, never only at a
return value. `run_backup` returning `{"ok": True}` while no archive was
written — or while the previous one was destroyed — is precisely the
"failure reports success" shape this ecosystem keeps producing, and a test
that trusts the summary cannot see it. So: `stat()`, bytes read back out of
the tar, rows read back out of the database, and search results compared
before and after.

WHICH DATABASE. SQLite by default, built from `db.models.Base.metadata` so
there is exactly one schema definition. Set `KVERN_TEST_DATABASE_URL` to run
the same tests against a throwaway Postgres instead — the name has to contain
"test", because the one mistake that cannot be undone here is pointing this
at a real `kvern`. Both were run; what differs between them is foreign keys
(real on Postgres) and the sort of a NULL year, and both are why the Postgres
run is worth having.
"""

from __future__ import annotations

import gzip
import hashlib
import importlib
import importlib.machinery
import inspect
import io
import os
import re
import socket
import subprocess
import sys
import tarfile
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select, text

import db.session as db_session
import paths
import settings as settings_mod
from archive import yearly
from db.models import ArchiveYear, Base, Category, Ignore, Programme, Season, Setting, Show
from scripts import restore_archives
from search import schema as S
from search.engine import Engine, Filters
from search.index_store import IndexWriter, SearchIndex
from subs import store as subs_store
from tests import fixtures

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent

#: The two queries every before/after comparison runs. Ordinary words from the
#: mockup's own corpus; the point is that the two sides agree, not what the
#: ranking does with them (`test_search_engine.py` owns that).
QUERIES = ("hunden", "er")


# --------------------------------------------------------------------------
# A world: a data volume, a database, and the mockup's corpus in both
# --------------------------------------------------------------------------


#: One schema per world, for the Postgres run. "An empty kvern" has to be a
#: second, genuinely empty database — and a test cannot create one — so the
#: two worlds get a schema each on the connection's `search_path` instead.
SCHEMAS = {"kvern": "kvern_world_a", "restored": "kvern_world_b"}


def _url(tmp_path: Path, name: str) -> str:
    configured = os.environ.get("KVERN_TEST_DATABASE_URL")
    if not configured:
        return f"sqlite:///{tmp_path / (name + '.db')}"
    database = configured.rsplit("/", 1)[-1].split("?")[0]
    if "test" not in database:
        raise RuntimeError(
            f"KVERN_TEST_DATABASE_URL={configured} does not look like a throwaway database "
            "— these tests drop and recreate every table they touch"
        )
    schema = SCHEMAS[name]
    base = create_engine(configured, future=True)
    with base.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
    base.dispose()
    separator = "&" if "?" in configured else "?"
    return f"{configured}{separator}options=-csearch_path%3D{schema}"


def _session(url: str):
    """Through `db/session.py`, not beside it.

    `scripts/rebuild_index.py` opens its own session from that module's
    globals, and the restore calls it for real — so a test database that was
    reachable only through a session object of its own would send the index
    rebuild to whatever `DATABASE_URL` happened to say.
    """
    db_session.DATABASE_URL = url
    db_session.reset_engine()
    engine = db_session.get_engine()
    # The whole schema, from the one definition there is. `db/models.py`
    # spells its JSON columns as a variant, so SQLite renders them too, and a
    # subset would not create anyway: `programmes.last_run_id` references
    # `runs`, and Postgres means that.
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return db_session.get_sessionmaker()()


@pytest.fixture(autouse=True)
def _leave_the_database_global_as_it_was():
    previous = db_session.DATABASE_URL
    yield
    db_session.DATABASE_URL = previous
    db_session.reset_engine()


def _point_paths(monkeypatch, root: Path, archives: Path) -> None:
    """Both processes read `paths.*` on every call, which is what lets one
    compose file move the whole volume — and what lets a test move it here."""
    monkeypatch.setattr(paths, "DATA_DIR", root)
    monkeypatch.setattr(paths, "ORIGINALS_DIR", root / "originals")
    monkeypatch.setattr(paths, "TRACKS_DIR", root / "tracks")
    monkeypatch.setattr(paths, "INDEX_DIR", root / "index")
    monkeypatch.setattr(paths, "INDEX_BUILD_DIR", root / "index.new")
    monkeypatch.setattr(paths, "ARCHIVE_DIR", archives)
    # The parsed-transcript cache is keyed by (programme id, sha256), so two
    # worlds holding the same programme share an entry — and a restore that
    # wrote NO file would still answer from the other world's parse. Cleared
    # on every world change so a missing file is a missing transcript.
    subs_store._parsed.cache_clear()


class World:
    def __init__(self, root: Path, archives: Path, session):
        self.root = root
        self.archives = archives
        self.session = session
        self.index = root / "index"

    def engine(self) -> Engine:
        return Engine(SearchIndex(self.index))

    def results(self, query: str) -> dict:
        """Everything criterion 37 compares across a restore: the count, the
        number of shows, every line, and the per-show grouping.

        THE LINES ARE SORTED, AND THE ORDER IS NOT COMPARED. Within one
        programme every line has the same sort key, so their order comes down
        to Tantivy's relevance score — which depends on per-segment statistics
        and therefore on how the index happened to be built. Two indexes built
        from the same data in a different sequence tie differently. The spec's
        claim is "the same results" and criterion 37's is "the same 14 lines";
        asserting a tie order would be asserting something neither promises,
        and would fail for a restore that is perfectly correct.
        """
        engine = self.engine()
        parsed = engine.parse(lambda words: {w: [w] for w in words}, query)
        context = settings_mod.load_context(self.session)
        # Above any total the fixture can produce. A page that stopped short
        # would compare its first 200 of 202 lines, and WHICH two were left
        # out depends on the tie order this method deliberately ignores.
        flat = engine.search(parsed, Filters(), context, group=False, limit=1000)
        grouped = engine.search(parsed, Filters(), context, group=True, limit=1000)
        assert len(flat["rows"]) == flat["total"], "raise the limit: the page is not the whole answer"
        return {
            "total": flat["total"],
            "shows": flat["shows"],
            "years": sorted(tuple(sorted(y.items())) for y in flat["years"]),
            "lines": sorted((r.prog, r.i, r.text, r.tier, r.cat, r.year) for r in flat["rows"]),
            "groups": sorted((r.show, r.count) for r in grouped["rows"]),
        }


@pytest.fixture
def world(tmp_path, monkeypatch):
    """The mockup's 21 shows and 155 programmes, on disk and in a database."""
    root = tmp_path / "data"
    archives = tmp_path / "archives"
    _point_paths(monkeypatch, root, archives)
    session = _session(_url(tmp_path, "kvern"))
    fixtures.seed(session, index_dir=root / "index")
    try:
        yield World(root, archives, session)
    finally:
        session.close()


@pytest.fixture
def empty_world(tmp_path, monkeypatch):
    """A kvern with nothing in it: no rows, no files, no index. The thing the
    spec calls "an empty kvern".

    A FIXTURE RATHER THAN A FUNCTION so that its session is CLOSED. On
    Postgres the two worlds are two schemas in one database, and a session
    left open holds its locks — the next test's `drop_all` on the same schema
    then waits for it for ever. (Found exactly that way: the suite passed on
    SQLite and hung on the second restore test against Postgres.)
    """
    built: list[World] = []

    def build(archives: Path) -> World:
        root = tmp_path / "restored"
        _point_paths(monkeypatch, root, archives)
        world = World(root, archives, _session(_url(tmp_path, "restored")))
        paths.ensure_dirs()
        built.append(world)
        return world

    yield build
    for world in built:
        world.session.close()


def take_daily_dump(world: World) -> dict:
    """What `kvern.sql` would carry: the operator's own tables, read out
    BEFORE the second world exists.

    The categories are the reason this exists — their two orders and two
    switches decide the ranking, so a comparison of search results before and
    after a restore is only meaningful if the dump's half of the restore
    happened too (spec "Restoring the dump").

    Taken before rather than copied across live, because building the second
    world re-points `db/session.py`'s globals: a dump is a thing you HAVE, not
    a query you run against a database you are in the middle of replacing.
    """
    return {
        "categories": [
            {"id": c.id, "name": c.name, "search_pos": c.search_pos, "search_on": c.search_on,
             "crawl_pos": c.crawl_pos, "crawl_on": c.crawl_on}
            for c in world.session.scalars(select(Category))
        ],
        "ignores": [
            {"scope": i.scope, "nrk_id": i.nrk_id} for i in world.session.scalars(select(Ignore))
        ],
    }


def restore_daily_dump(world: World, dump: dict) -> None:
    for row in dump["categories"]:
        world.session.add(Category(**row))
    for row in dump["ignores"]:
        world.session.add(Ignore(**row))
    world.session.commit()


def rebuild_index(world: World) -> int:
    """What any index rebuild has to do, from the two stores that survive one.

    NOT `scripts/rebuild_index.py`, which is another file's and has its own
    tests: this reads only the restored database and the restored files, which
    is exactly the claim under test — "the same query gives the same results,
    and no request was made to NRK". If the real command ever needs more than
    these two sources, it has stopped being a rebuild.
    """
    subs_store._parsed.cache_clear()
    writer = IndexWriter(world.index)
    lines = 0
    rows = list(world.session.scalars(select(Programme).where(Programme.line_count > 0)))
    for programme in rows:
        show = world.session.get(Show, programme.show_id)
        cues = subs_store.lines(programme)
        aired = programme.aired_on
        docs = [
            S.LineDoc(
                prog=programme.id, show=programme.show_id,
                cat=(show.category_id if show else "") or "",
                year=programme.year or 0,
                ord=S.sort_ord(programme.year, aired.month if aired else 1,
                               aired.day if aired else 1, programme.episode_number),
                nn=programme.language == "nn", tr=programme.translated == "yes",
                expired=programme.state == "expired",
                ms=cue.start_ms, i=i, text=cue.text,
            )
            for i, cue in enumerate(cues)
        ]
        lines += writer.replace_programme(programme.id, docs)
    writer.commit()
    writer.close()
    return lines


def snapshot(directory: Path) -> dict[str, tuple[int, bytes]]:
    """Every archive by name, with its mtime and its CONTENT.

    The mtime answers "was this file rewritten", which is what criterion 36
    asks. The bytes answer "was it rewritten with the same thing", which is
    the question a test that only compared mtimes could be fooled on — and
    the archives are byte-deterministic precisely so that it can be asked.
    """
    return {
        p.name: (p.stat().st_mtime_ns, p.read_bytes())
        for p in sorted(directory.glob(f"{yearly.PREFIX}*{yearly.SUFFIX}"))
    }


@pytest.fixture
def no_network(monkeypatch):
    """Nothing in the restore may reach the network (spec: "without a request
    to NRK").

    Guarded at the socket, not at a client: that catches `requests`, `httpx`,
    `urllib` and anything else, including a library this test does not know
    about. Loopback stays open because the test's own Postgres may be there —
    NRK is `psapi.nrk.no` and `undertekst.nrk.no`, which both have to be
    resolved first.
    """
    allowed = {"localhost", "127.0.0.1", "::1", ""}
    real_getaddrinfo = socket.getaddrinfo
    reached: list[str] = []

    def guard(host, *a, **kw):
        if str(host) not in allowed:
            reached.append(str(host))
            raise AssertionError(f"the network was used: {host}")
        return real_getaddrinfo(host, *a, **kw)

    monkeypatch.setattr(socket, "getaddrinfo", guard)
    yield reached
    assert reached == []


# --------------------------------------------------------------------------
# Writing (criterion 36, spec "Yearly archives")
# --------------------------------------------------------------------------


def test_back_up_now_writes_one_file_per_year(world):
    """Criterion 36, first half — and the numbers the Settings page prints
    are measured off the folder, not off the run."""
    result = yearly.run_backup(world.session, log=lambda *a: None)

    years = {y for (y,) in world.session.execute(select(Programme.year).distinct()) if y}
    on_disk = sorted(p.name for p in world.archives.glob("kvern-*.tar.gz"))
    assert result["ok"], result["failed"]
    assert len(on_disk) == len(years)
    assert on_disk == sorted(f"kvern-{y:04d}.tar.gz" for y in years)

    recorded = {row.year: row for row in world.session.scalars(select(ArchiveYear))}
    assert set(recorded) == years
    for year, row in recorded.items():
        assert row.size_bytes == yearly.archive_path(year, world.archives).stat().st_size
        assert row.programmes == len(
            list(world.session.scalars(select(Programme.id).where(Programme.year == year)))
        )

    row = settings_mod.get_settings(world.session)
    assert row.archive_state == "idle"
    assert row.archive_files == len(on_disk)
    assert row.archive_bytes == sum(p.stat().st_size for p in world.archives.glob("kvern-*.tar.gz"))
    assert row.archive_at is not None


def test_every_programme_of_the_year_is_in_the_archive_even_without_subtitles(world):
    """A Norway-only or expired episode has no file, but its catalogue row is
    what brings the library's states back — so it is archived too."""
    yearly.run_backup(world.session, log=lambda *a: None)
    fileless = world.session.scalars(
        select(Programme).where(Programme.line_count == 0).order_by(Programme.id)
    ).first()
    assert fileless is not None, "the fixture has subtitles for everything"
    year = fileless.year

    with yearly.open_archive(yearly.archive_path(year, world.archives)) as reader:
        archived = {p["id"]: p for p in reader.catalogue["programmes"]}
        files = {pid for kind, pid, _ in reader.files() if kind == "originals"}
    expected = {
        p for (p,) in world.session.execute(select(Programme.id).where(Programme.year == year))
    }
    assert archived.keys() == expected
    assert fileless.id in archived and fileless.id not in files
    assert archived[fileless.id]["state"] == fileless.state
    assert reader.manifest["originals"] == len(files) < reader.manifest["programmes"]


def test_the_archive_carries_the_shows_and_seasons_its_programmes_need(world):
    yearly.run_backup(world.session, log=lambda *a: None)
    with yearly.open_archive(yearly.archive_path(2019, world.archives)) as reader:
        catalogue = reader.catalogue
    needed = {p["show_id"] for p in catalogue["programmes"]}
    assert {s["id"] for s in catalogue["shows"]} == needed
    assert {s["id"] for s in catalogue["seasons"]} >= {
        p["season_id"] for p in catalogue["programmes"] if p["season_id"]
    }
    assert {c["id"] for c in catalogue["categories"]} == {
        s["category_id"] for s in catalogue["shows"] if s["category_id"]
    }


def test_the_archive_never_carries_the_ignored_flag(world):
    """`ignored` is a mirror of the `ignores` table, which is in the daily
    dump. Archiving it would make ignoring one show rewrite thirty archives."""
    yearly.run_backup(world.session, log=lambda *a: None)
    with yearly.open_archive(yearly.archive_path(2019, world.archives)) as reader:
        rows = reader.catalogue["programmes"] + reader.catalogue["shows"]
    assert all("ignored" not in row for row in rows)


# --------------------------------------------------------------------------
# "Comparing with NRK"
# --------------------------------------------------------------------------


def test_an_unpacked_original_is_byte_for_byte_what_nrk_served(world):
    """Spec scenario "Comparing with NRK", end to end and with the standard
    tool: `tarfile` here, `tar xzf` for a person."""
    yearly.run_backup(world.session, log=lambda *a: None)

    checked = 0
    for year in (2019, 2024):
        path = yearly.archive_path(year, world.archives)
        with tarfile.open(path, "r:gz") as tar:
            for member in tar.getmembers():
                if "/originals/" not in member.name:
                    continue
                programme_id = Path(member.name).stem
                served = subs_store.read_original(programme_id)
                assert tar.extractfile(member).read() == served
                row = world.session.get(Programme, programme_id)
                assert hashlib.sha256(served).hexdigest() == row.subtitle_sha256
                checked += 1
    assert checked > 5


def test_the_track_list_comes_back_byte_for_byte_too(world):
    yearly.run_backup(world.session, log=lambda *a: None)
    with tarfile.open(yearly.archive_path(2019, world.archives), "r:gz") as tar:
        member = next(m for m in tar.getmembers() if "/tracks/" in m.name)
        programme_id = Path(member.name).stem
        assert tar.extractfile(member).read() == gzip.open(paths.tracks_path(programme_id), "rb").read()


# --------------------------------------------------------------------------
# "Nothing changed in 2014" (criterion 36, second half)
# --------------------------------------------------------------------------


def test_a_second_run_with_nothing_changed_rewrites_no_file(world):
    yearly.run_backup(world.session, log=lambda *a: None)
    before = snapshot(world.archives)
    assert before

    result = yearly.run_backup(world.session, log=lambda *a: None)

    assert result["written"] == []
    assert sorted(result["skipped"]) == sorted(
        {int(n[len("kvern-"):-len(".tar.gz")]) for n in before}
    )
    assert snapshot(world.archives) == before, "an archive was rewritten with nothing to change"


def test_a_nightly_check_that_adds_2026_leaves_2014_untouched(world):
    """The spec's own scenario, including the part that makes it hard: a
    nightly check touches `last_checked_at` on everything it looks at, and
    none of those columns may be in the digest."""
    yearly.run_backup(world.session, log=lambda *a: None)
    before = snapshot(world.archives)

    now = datetime.now(timezone.utc)
    for programme in world.session.scalars(select(Programme)):
        programme.last_checked_at = now
        programme.next_check_at = now + timedelta(days=30)
    older = world.session.scalars(select(Programme).where(Programme.year == 2026)).first()
    new = Programme(
        id="newly-crawled-2026", show_id=older.show_id, season_id=older.season_id,
        title="A new one", year=2026, aired_on=older.aired_on, state="subtitled",
        subtitle_sha256="f" * 64, line_count=3, language="nb", translated="no",
    )
    world.session.add(new)
    world.session.commit()

    result = yearly.run_backup(world.session, log=lambda *a: None)
    after = snapshot(world.archives)

    assert [w["year"] for w in result["written"]] == [2026]
    assert after["kvern-2014.tar.gz"] == before["kvern-2014.tar.gz"]
    assert after["kvern-2026.tar.gz"] != before["kvern-2026.tar.gz"]
    assert {name for name in after if after[name] != before.get(name)} == {"kvern-2026.tar.gz"}


def test_a_missing_archive_is_written_again_even_though_nothing_changed(world):
    """The digest alone would say "up to date" for a folder that is empty."""
    yearly.run_backup(world.session, log=lambda *a: None)
    yearly.archive_path(2014, world.archives).unlink()

    plans = {p.year: p for p in yearly.plan(world.session, world.archives)}
    assert plans[2014].needs_write and plans[2014].reason == "archive is missing"
    assert not plans[2015].needs_write

    result = yearly.run_backup(world.session, log=lambda *a: None)
    assert [w["year"] for w in result["written"]] == [2014]
    assert yearly.archive_path(2014, world.archives).is_file()


# --------------------------------------------------------------------------
# "A failed write SHALL leave the previous archive intact"
# --------------------------------------------------------------------------


def test_a_write_that_fails_part_way_leaves_the_previous_archive_readable(world, monkeypatch):
    yearly.run_backup(world.session, log=lambda *a: None)
    before = snapshot(world.archives)

    # Force 2019 to be replanned, then break the read of its third file —
    # part way through, with members already streamed into the temporary one.
    victim = world.session.scalars(select(Programme).where(Programme.year == 2019)).first()
    victim.subtitle_label = "changed, so the year is rewritten"
    victim.line_count += 0
    world.session.commit()
    world.session.execute(
        ArchiveYear.__table__.update().where(ArchiveYear.year == 2019).values(content_digest="stale")
    )
    world.session.commit()

    real = subs_store.read_original
    seen: list[str] = []

    def failing(programme_id: str):
        seen.append(programme_id)
        if len(seen) == 3:
            raise OSError("disk went away")
        return real(programme_id)

    monkeypatch.setattr(subs_store, "read_original", failing)
    result = yearly.run_backup(world.session, log=lambda *a: None)

    assert result["ok"] is False
    assert [f["year"] for f in result["failed"]] == [2019]
    assert "disk went away" in result["failed"][0]["error"]
    assert "FAILED" in result["note"]

    after = snapshot(world.archives)
    assert after["kvern-2019.tar.gz"] == before["kvern-2019.tar.gz"]
    with yearly.open_archive(yearly.archive_path(2019, world.archives)) as reader:
        assert reader.manifest["year"] == 2019
    assert list(world.archives.glob(".*tmp")) == [], "a half-written archive was left behind"

    row = settings_mod.get_settings(world.session)
    assert row.archive_state == "idle", "a failed run must not leave the button disabled"
    assert row.archive_files == len(after)


def test_a_failed_year_does_not_advance_the_last_updated_date(world, monkeypatch):
    """The Settings page prints `archive_at` as "last updated". After a run
    that failed it has to still read the last date on which the archives were
    genuinely complete."""
    yearly.run_backup(world.session, log=lambda *a: None)
    first = settings_mod.get_settings(world.session).archive_at
    assert first is not None

    monkeypatch.setattr(yearly, "write_year", _boom)
    world.session.execute(ArchiveYear.__table__.delete())
    world.session.commit()

    result = yearly.run_backup(world.session, log=lambda *a: None)
    row = settings_mod.get_settings(world.session)

    assert result["ok"] is False
    assert len(result["failed"]) == 33
    assert row.archive_at == first
    assert row.archive_state == "idle"


def _boom(*a, **kw):
    raise RuntimeError("no")


def test_the_run_claims_the_request_before_it_starts(world):
    """`backup_requested_at` is cleared at the START, so a second press during
    a long run is a new request rather than one this run swallows."""
    row = settings_mod.get_settings(world.session)
    row.backup_requested_at = datetime.now(timezone.utc)
    world.session.commit()

    yearly.run_backup(world.session, log=lambda *a: None)
    assert settings_mod.get_settings(world.session).backup_requested_at is None


# --------------------------------------------------------------------------
# The folder is configurable
# --------------------------------------------------------------------------


def test_the_folder_comes_from_kvern_archive_dir_and_nowhere_else(tmp_path, monkeypatch):
    elsewhere = tmp_path / "another-mount"
    monkeypatch.setenv("KVERN_ARCHIVE_DIR", str(elsewhere))
    try:
        importlib.reload(paths)
        assert paths.ARCHIVE_DIR == elsewhere
        assert yearly.archive_dir() == elsewhere
        assert yearly.archive_path(2014).parent == elsewhere
    finally:
        monkeypatch.delenv("KVERN_ARCHIVE_DIR", raising=False)
        importlib.reload(paths)


def test_one_run_can_be_pointed_somewhere_else_without_changing_the_setting(world, tmp_path):
    copy = tmp_path / "usb-stick"
    result = yearly.run_backup(world.session, directory=copy, log=lambda *a: None)
    assert result["ok"]
    assert list(copy.glob("kvern-*.tar.gz"))
    assert not list(world.archives.glob("kvern-*.tar.gz"))


# --------------------------------------------------------------------------
# "Restore" and "Index deleted"
# --------------------------------------------------------------------------


def test_restoring_an_empty_kvern_gives_the_same_results(world, empty_world, no_network):
    """Spec scenario "Restore", and acceptance criterion 37.

    Everything is checked on the other side: the rows, the files, the hashes
    and the search results — with the index rebuilt from what the restore put
    on disk, and with the network closed for the whole of it.
    """
    yearly.run_backup(world.session, log=lambda *a: None)
    before = {q: world.results(q) for q in QUERIES}
    assert all(out["total"] > 0 for out in before.values()), "the fixture answers neither query"
    served = {
        row.id: subs_store.read_original(row.id)
        for row in world.session.scalars(select(Programme).where(Programme.line_count > 0))
    }
    counted = {
        "shows": len(list(world.session.scalars(select(Show)))),
        "programmes": len(list(world.session.scalars(select(Programme)))),
    }
    dump = take_daily_dump(world)

    target = empty_world(world.archives)
    restore_daily_dump(target, dump)

    # THE REAL REBUILD, not a stand-in: `scripts/rebuild_index.py` reads the
    # restored database and the restored files and nothing else, which is the
    # claim under test. The socket is shut for the whole of it.
    result = restore_archives.run(directory=world.archives, session=target.session,
                                  log=lambda *a: None)

    assert result["ok"], result["problems"]
    assert result["archives"] == 33
    assert result["index"] == "scripts.rebuild_index.run()"
    assert len(list(target.session.scalars(select(Show)))) == counted["shows"]
    assert len(list(target.session.scalars(select(Programme)))) == counted["programmes"]

    for programme_id, body in served.items():
        assert subs_store.read_original(programme_id) == body
        assert paths.tracks_path(programme_id).is_file()

    subs_store._parsed.cache_clear()
    for query in QUERIES:
        assert target.results(query) == before[query], f"{query} answers differently after a restore"


def _download():
    import app as app_module
    from tests.conftest import AUTH

    return app_module.app.test_client().get("/api/backup/download", headers=AUTH)


def test_the_download_restores_an_empty_kvern(world, empty_world, tmp_path, no_network):
    """The whole point of the copy: from the file in the operator's Downloads
    folder back to the same search results."""
    yearly.run_backup(world.session, log=lambda *a: None)
    before = {q: world.results(q) for q in QUERIES}
    originals = {p.name: p.read_bytes() for p in yearly.existing()}

    response = _download()
    assert response.status_code == 200
    assert len(response.data) == int(response.headers["Content-Length"])
    assert re.search(r'filename="kvern-archive-\d{4}-\d\d-\d\d\.tar"',
                     response.headers["Content-Disposition"])
    saved = tmp_path / "Downloads"
    saved.mkdir()
    # The system's own tar, not Python's: the operator unpacks it with that.
    subprocess.run(["tar", "-xf", "-", "-C", str(saved)], input=response.data, check=True)
    unpacked = saved / "kvern-archive"
    assert {p.name: p.read_bytes() for p in unpacked.iterdir()} == originals

    dump = take_daily_dump(world)
    target = empty_world(tmp_path / "nothing-here")
    restore_daily_dump(target, dump)
    result = restore_archives.run(directory=unpacked, session=target.session, log=lambda *a: None)
    assert result["ok"], result["problems"]
    subs_store._parsed.cache_clear()
    for query in QUERIES:
        assert target.results(query) == before[query]


def test_there_is_nothing_to_download_before_the_first_backup(world):
    assert _download().status_code == 404


def test_a_backup_during_the_download_does_not_mix_into_it(world):
    from archive.bundle import Bundle

    yearly.run_backup(world.session, log=lambda *a: None)
    path = yearly.existing()[-1]
    was = path.read_bytes()
    bundle = Bundle()
    fresh = path.with_name(".new")
    fresh.write_bytes(b"a newer and much longer archive" * 1000)
    os.replace(fresh, path)
    sent = b"".join(bundle)
    assert len(sent) == bundle.size
    with tarfile.open(fileobj=io.BytesIO(sent)) as tar:
        assert tar.extractfile(f"kvern-archive/{path.name}").read() == was


def test_the_download_needs_the_operator(world):
    import app as app_module

    yearly.run_backup(world.session, log=lambda *a: None)
    assert app_module.app.test_client().get("/api/backup/download").status_code == 401


def test_restoring_is_safe_to_run_twice(world, empty_world, monkeypatch, no_network):
    yearly.run_backup(world.session, log=lambda *a: None)
    dump = take_daily_dump(world)
    target = empty_world(world.archives)
    restore_daily_dump(target, dump)
    monkeypatch.setattr(restore_archives, "_rebuild_index", lambda log: "stand-in")

    first = restore_archives.run(directory=world.archives, session=target.session, log=lambda *a: None)
    rebuild_index(target)
    once = {q: target.results(q) for q in QUERIES}

    second = restore_archives.run(directory=world.archives, session=target.session, log=lambda *a: None)
    rebuild_index(target)

    assert second["ok"] and second["problems"] == []
    assert second["programmes"] == first["programmes"]
    # Upserts, not inserts: the second pass must not double the catalogue.
    assert len(list(target.session.scalars(select(Programme)))) == first["programmes"]
    assert {q: target.results(q) for q in QUERIES} == once


def test_restoring_into_a_kvern_with_no_dump_still_creates_its_categories(world, empty_world, monkeypatch):
    """Without the daily dump there are no category rows at all, and a show's
    foreign key has nowhere to land. The archive carries the name so a restore
    from the archives ALONE still works."""
    yearly.run_backup(world.session, log=lambda *a: None)
    expected = {s.category_id for s in world.session.scalars(select(Show)) if s.category_id}
    target = empty_world(world.archives)
    monkeypatch.setattr(restore_archives, "_rebuild_index", lambda log: "stand-in")

    result = restore_archives.run(directory=world.archives, session=target.session, log=lambda *a: None)

    assert result["ok"], result["problems"]
    assert {c.id for c in target.session.scalars(select(Category))} == expected
    # Created with the defaults, because the operator's order is the dump's.
    assert all(c.search_pos == 1000 for c in target.session.scalars(select(Category)))


def test_restoring_the_dump_keeps_ignored_shows_ignored(world, empty_world, monkeypatch):
    """Spec scenario "Restoring the dump": the `ignores` table comes from
    `kvern.sql`, the catalogue comes from the archives, and the mirror flag on
    the show is put back by the restore."""
    yearly.run_backup(world.session, log=lambda *a: None)
    ignored = {row.nrk_id for row in world.session.scalars(select(Ignore)) if row.scope == "show"}
    assert ignored, "the fixture ignores nothing — the scenario cannot be checked"
    dump = take_daily_dump(world)

    target = empty_world(world.archives)
    restore_daily_dump(target, dump)
    monkeypatch.setattr(restore_archives, "_rebuild_index", lambda log: "stand-in")
    restore_archives.run(directory=world.archives, session=target.session, log=lambda *a: None)

    for show_id in ignored:
        assert target.session.get(Show, show_id).ignored is True
    assert settings_mod.load_context(target.session).ignored_shows == ignored


def test_un_ignoring_is_restored_too(world, empty_world, monkeypatch):
    """The flag is cleared as well as set, so a dump taken after an un-ignore
    does not leave a show hidden for ever."""
    yearly.run_backup(world.session, log=lambda *a: None)
    target = empty_world(world.archives)
    monkeypatch.setattr(restore_archives, "_rebuild_index", lambda log: "stand-in")
    restore_archives.run(directory=world.archives, session=target.session, log=lambda *a: None)

    stray = target.session.scalars(select(Show)).first()
    stray.ignored = True
    target.session.commit()

    restore_archives.run(directory=world.archives, session=target.session, log=lambda *a: None)
    assert target.session.get(Show, stray.id).ignored is False


def test_a_deleted_index_rebuilds_to_the_same_results(world, no_network):
    """Spec scenario "Index deleted". The real command is
    `python -m scripts.rebuild_index`, which is another file's; what is
    checked here is the claim the archives rest on — that the stored files and
    the database are enough, with the network closed."""
    before = {q: world.results(q) for q in QUERIES}
    import shutil

    shutil.rmtree(world.index)
    assert world.engine().store.ready() is False

    rebuild_index(world)
    assert {q: world.results(q) for q in QUERIES} == before


def test_a_damaged_archive_is_reported_and_the_others_still_restore(world, empty_world, monkeypatch):
    yearly.run_backup(world.session, log=lambda *a: None)
    survivor = world.session.scalars(select(Programme.id).where(Programme.year == 2019)).first()
    yearly.archive_path(2014, world.archives).write_bytes(b"not a gzip at all")

    target = empty_world(world.archives)
    monkeypatch.setattr(restore_archives, "_rebuild_index", lambda log: "stand-in")
    result = restore_archives.run(directory=world.archives, session=target.session, log=lambda *a: None)

    assert result["ok"] is False
    assert any("kvern-2014" in p for p in result["problems"])
    assert result["archives"] == 32
    assert target.session.get(Programme, survivor) is not None


# --------------------------------------------------------------------------
# The coupling to scripts/rebuild_index.py
# --------------------------------------------------------------------------


def test_the_real_rebuild_command_can_still_be_called_with_no_arguments():
    """THE COUPLING, ASSERTED. `scripts/rebuild_index.py` is another file's,
    and the restore calls its `run()` in process. A signature that grew a
    required argument would send every restore down the subprocess fallback
    silently; this fails instead."""
    import scripts.rebuild_index as rebuild_index

    required = [
        p for p in inspect.signature(rebuild_index.run).parameters.values()
        if p.default is inspect.Parameter.empty
    ]
    assert required == []


def test_the_rebuild_hook_calls_the_module_when_it_takes_no_arguments(monkeypatch):
    calls = []
    fake = types.ModuleType(restore_archives.REBUILD_MODULE)
    fake.__spec__ = importlib.machinery.ModuleSpec(restore_archives.REBUILD_MODULE, None)
    fake.run = lambda: calls.append("run")
    monkeypatch.setitem(sys.modules, restore_archives.REBUILD_MODULE, fake)

    assert restore_archives._rebuild_index(lambda *a: None).endswith(".run()")
    assert calls == ["run"]


def test_the_rebuild_hook_falls_back_to_the_documented_command(monkeypatch):
    """When the module cannot be imported, the COMMAND is what is relied on —
    the same one `search/index_store.py` prints in its own error message. And
    a command that fails has to be reported, not passed over."""
    monkeypatch.setattr(restore_archives.importlib.util, "find_spec", lambda name: None)
    ran: list[list[str]] = []

    def fake_run(argv, **kw):
        ran.append(argv)
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(restore_archives.subprocess, "run", fake_run)
    assert restore_archives._rebuild_index(lambda *a: None) == "python -m scripts.rebuild_index"
    assert ran == [[sys.executable, "-m", "scripts.rebuild_index"]]

    monkeypatch.setattr(restore_archives.subprocess, "run",
                        lambda argv, **kw: types.SimpleNamespace(returncode=2))
    with pytest.raises(RuntimeError, match="exited 2"):
        restore_archives._rebuild_index(lambda *a: None)


# --------------------------------------------------------------------------
# The daily dump (criterion 38)
# --------------------------------------------------------------------------


def _kvern_exclusions() -> set[str]:
    import re

    text = (REPO / "backup" / "entrypoint.sh").read_text(encoding="utf-8")
    arm = re.search(r"^\s*kvern\)\s*echo \"([^\"]*)\"", text, re.M)
    assert arm, "backup/entrypoint.sh has no kvern arm in exclusions_for()"
    return set(re.findall(r"--exclude-table-data=([A-Za-z0-9_]+)", arm.group(1)))


def test_kvern_is_in_the_daily_backup_set():
    import re

    text = (REPO / "backup" / "entrypoint.sh").read_text(encoding="utf-8")
    names = re.search(r'^\s*DATABASES="([^"]*)"', text, re.M).group(1).split()
    assert "kvern" in names


def test_the_dump_drops_the_rebuildable_tables_and_keeps_the_operator_s(world):
    """Criterion 38, checked against the SCHEMA rather than a remembered list:
    every excluded name must be a real table, and no table holding the
    operator's own data may be among them."""
    excluded = _kvern_exclusions()
    tables = set(Base.metadata.tables)

    assert excluded == {"shows", "seasons", "programmes", "word_forms"}
    assert excluded <= tables, f"not a kvern table: {sorted(excluded - tables)}"
    operator = {"settings", "categories", "saved_searches", "recent_searches",
                "ignores", "runs", "run_items", "archive_years"}
    assert operator <= tables
    assert excluded & operator == set()


def test_every_excluded_table_is_restorable_from_an_archive_or_an_import(world):
    """The declaration is not a comment: `shows`, `seasons` and `programmes`
    really do come back out of the archives, which is what makes excluding
    them a decision rather than a loss."""
    yearly.run_backup(world.session, log=lambda *a: None)
    with yearly.open_archive(yearly.archive_path(2019, world.archives)) as reader:
        carried = {key for key, rows in reader.catalogue.items() if rows}
    assert {"shows", "seasons", "programmes"} <= carried
    # word_forms is the fourth, and its source is an import, not an archive.
    assert (ROOT / "scripts" / "import_ordbank.py").is_file()


def test_check_backup_sources_still_exits_clean():
    """`bin/_check_backup_sources.py` is the guard that an excluded table
    cannot be sourceless. Adding four exclusions without declaring them is
    exactly what it exists to catch, so it is run here."""
    done = subprocess.run(
        [sys.executable, str(REPO / "bin" / "_check_backup_sources.py")],
        cwd=str(REPO), capture_output=True, text=True, check=False,
    )
    assert done.returncode == 0, done.stderr
    problems = [line for line in done.stdout.splitlines() if line.startswith("P:")]
    assert problems == [], "\n".join(problems)
    assert "EXCLUSIONS=8" in done.stdout
