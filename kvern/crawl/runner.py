"""
crawl/runner.py — the three passes of design K5, and the one loop that owns
every write kvern makes.

THE SHAPE OF THE CRAWL (K5):

  1. the letter lists — about 30 requests, minutes;
  2. the category lists, so a title's category is known early. If that
     endpoint is gone, the category arrives with pass 3 and unread titles
     wait under "Other";
  3. per category, IN THE OPERATOR'S CRAWL ORDER: read each show and its
     seasons, then for each available episode the playback manifest and the
     subtitle file.

PROGRESS IS THE ROW (spec "The first full crawl ... survives restarts").
There is no queue, no cursor and no lock. A programme's result and its state
are written in ONE transaction, `waiting` means exactly "not finished", and a
crawler that starts again asks for the next waiting programme in the
operator's order. A kill at any instant therefore loses nothing: the work
either happened, row and all, or it did not.

AND IT REPEATS NOTHING EITHER, which takes one more rule. The two writes a
programme needs — the subtitle file on disk, the row in Postgres — cannot be
one transaction, so the ORDER is chosen so that every crash window is
recoverable without asking NRK twice:

    track list to disk  ->  subtitle file to disk  ->  index  ->  the row

A `waiting` programme that has never finished (`subtitle_fetched_at IS NULL`)
but already has files on `kvern_data` is one that was interrupted between
those steps, so the files are REUSED and no request is made. Acceptance 27 —
"the stand-in's log shows no subtitle file fetched twice" — is that rule, and
`tests/test_crawler.py` kills the crawler at random instants and compares the
log with an uninterrupted run.

WANTED STATE IS RE-READ BEFORE EVERY PROGRAMME (design K1). Pause, speed,
category order, category switches, "check now", "try failed again", the trial
and the backup wish all live in the settings row, which the UI writes and
this loop reads — which is the whole reason a reordered category changes
which programme is next, with nothing restarted anywhere.

WHAT THIS MODULE DELIBERATELY DOES NOT DO: it makes no decision about WHEN to
check (that is `crawl/checks.py`, design K13), it ranks nothing, and it never
writes `Show.ignored` or `Programme.ignored` — ignoring is the operator's,
and the crawler only ever reads it in order to leave those shows alone.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select, update

import paths
import settings as settings_mod
from crawl import field as field_map
from crawl.states import episode_state, line_docs, recompute_show
from db.models import Category, Programme, Run, RunItem, Season, Show
from db.session import session_scope
from nrk import shapes
from nrk.client import FetchError, NrkClient
from nrk.limiter import Stopped, as_utc
from search.index_store import IndexWriter
from subs import store
from subs.classify import tracks_from_raw, translation_state, written_standard
from subs.vtt import SubtitleError, line_texts, parse_vtt

#: The crawler writes its heartbeat at most this often. `api/crawler_api.py`
#: calls a beat older than 30 s a dead crawler — "three times its own 10 s
#: beat, so a slow request never reads as a dead process". This is that beat.
HEARTBEAT_SECONDS = 10.0

#: How often the map of the crawl re-reads a category's counts (design K12).
#: That query is the only one in the loop that is O(category), and a square is
#: 100 programmes — so asking five times per square is already five times more
#: often than it can change the picture, while asking every programme would
#: spend a group-by on a question whose answer cannot have moved.
FIELD_EVERY = 20

#: Design K13: "Subtitles younger than a week are fetched once more after a
#: week, because live subtitles are often corrected."
REFETCH_AFTER_DAYS = 7

#: How many programmes a run lists individually before the history collapses
#: the rest into one line. The mockup's own history shows a few details and
#: then "35 more programmes": it is a history, not 35,000 rows nobody opens
#: (`db/models.py`, `RunItem`).
MAX_FAIL_ITEMS = 25
MAX_OK_ITEMS = 8
#: Always last: `api/crawler_api.py` orders a run's items by position.
SUMMARY_POSITION = 9999

#: The thousands separator the mockup's own `nf()` uses (U+202F, narrow
#: no-break space). A run's items are strings the crawler writes and the page
#: prints unchanged (`API.md`), so they have to be formatted like the numbers
#: they sit beside rather than in a second style invented here.
THIN_SPACE = " "

#: Where a title waits when NRK's category endpoint is gone (design K5's
#: fallback). A real row rather than a NULL `category_id`, because the crawler
#: page draws one line per Category and a NULL has no line to be drawn on.
OTHER_CATEGORY_ID = "other"

#: Titles stored per transaction; a few seconds on the VPS, well inside the
#: 30 s after which the page calls the crawler not running.
TITLES_PER_COMMIT = 200
OTHER_CATEGORY_NAME = "Other"

#: What the history prints for a programme that added no lines.
STATE_WORD = {
    "geo": "Norway only",
    "none": "No subtitles",
    "expired": "Expired",
    "upcoming": "Upcoming",
}

#: A non-playable manifest reason, as an episode state. `parse_manifest` has
#: already refused to guess at an unknown one, so these four are all that can
#: arrive.
MANIFEST_STATE = {"geo": "geo", "expired": "expired", "upcoming": "upcoming", "none": "none"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def nf(n: int) -> str:
    """`13210` -> `13 210`, with the mockup's own separator."""
    return f"{int(n):,}".replace(",", THIN_SPACE)


#: Design K13's spread, and the spec's "every Norway-only show is checked at
#: least once in any 31 days".
SPREAD_DAYS = 31


def first_check_at(show_id: str, now: datetime) -> datetime:
    """When a show that has just been read is next due (design K13).

    SEEDED THE MOMENT THE SHOW IS READ, not by the first check, because the
    monthly recheck is a per-show date and a catalogue whose dates are all
    NULL has no thirty-first to take. Derived from the show's own id so the
    spread is even, and so two crawlers reading the same catalogue agree
    about which night each show belongs to.
    """
    offset = int(hashlib.blake2b(show_id.encode("utf-8"), digest_size=4).hexdigest(), 16)
    return now + timedelta(days=offset % SPREAD_DAYS, hours=offset % 7)


# --------------------------------------------------------------------------
# The wanted state — one read, before every programme (design K1)
# --------------------------------------------------------------------------


@dataclass
class Wanted:
    now: datetime
    started: bool = False
    running: bool = False
    rps: float = 1.0
    #: Categories switched ON for download, in the operator's crawl order.
    crawl_order: list[str] = field(default_factory=list)
    #: Switched off, kept so a category that is off is never mistaken for one
    #: that is finished.
    crawl_off: set[str] = field(default_factory=set)
    check_at: datetime | None = None
    retry_run: int | None = None
    trial: int | None = None
    #: Read and reported, never acted on here: the yearly archives belong to
    #: `archive/`, and a crawler that wrote them would be a second writer of
    #: the same files (design K2). `Crawler.on_backup_requested` is the hook
    #: that process registers.
    backup_at: datetime | None = None
    nightly: bool = True
    nightly_time: str = "03:00"
    reread_week: bool = True
    recheck_month: bool = True
    throttled_until: datetime | None = None


def read_wanted(session, now: datetime | None = None) -> Wanted:
    s = settings_mod.get_settings(session)
    cats = settings_mod.categories(session, "crawl")
    return Wanted(
        now=now or utcnow(),
        started=bool(s.crawl_started),
        running=bool(s.crawl_running),
        rps=float(s.rps or 1.0),
        crawl_order=[c.id for c in cats if c.crawl_on],
        crawl_off={c.id for c in cats if not c.crawl_on},
        check_at=as_utc(s.check_requested_at),
        retry_run=s.retry_requested_run,
        trial=s.trial_requested,
        backup_at=as_utc(s.backup_requested_at),
        nightly=bool(s.nightly),
        nightly_time=s.nightly_time or "03:00",
        reread_week=bool(s.reread_week),
        recheck_month=bool(s.recheck_month),
        throttled_until=as_utc(s.throttled_until),
    )


# --------------------------------------------------------------------------
# The history (spec "Every run is kept in a history")
# --------------------------------------------------------------------------


def open_run(session, kind: str, note: str | None = None, detail: dict | None = None,
             now: datetime | None = None) -> Run:
    """`now` is the CRAWLER'S clock, not the wall clock.

    `checks.nightly_due` compares "the time tonight's check was due" with
    "when the last run started", so a run stamped from a different clock than
    the one deciding would make the nightly check fire twice or never — which
    is exactly what a test with a movable clock would then fail to catch.
    """
    run = Run(kind=kind, status="running", started_at=now or utcnow(), note=note, detail=detail)
    session.add(run)
    session.flush()
    return run


def close_run(session, run_id: int | None, status: str = "done",
              now: datetime | None = None) -> None:
    if run_id is None:
        return
    run = session.get(Run, run_id)
    if run is None or run.status != "running":
        return
    run.status = status
    run.finished_at = now or utcnow()


class RunLog:
    """The capped item writer for one run (spec "Opening a run").

    EVERYTHING IT NEEDS IS IN THE DATABASE, nothing is carried in a Python
    object between calls: the detail rows are counted from `run_items` and
    the collapsed tail is kept as two numbers in `Run.detail`. A crawler that
    is killed and restarted mid-run therefore continues the same history
    instead of starting its detail lines again — which a counter in memory
    would do silently, and which a run's own "35 more programmes" would then
    under-report for ever.
    """

    def __init__(self, session, run_id: int):
        self.session = session
        self.run_id = run_id
        self.run = session.get(Run, run_id)
        rows = session.execute(
            select(RunItem.kind, RunItem.position).where(RunItem.run_id == run_id)
        ).all()
        self.fails = sum(1 for k, p in rows if k == "fail" and p != SUMMARY_POSITION)
        self.oks = sum(1 for k, p in rows if k == "ok" and p != SUMMARY_POSITION)
        detail = dict((self.run.detail if self.run else None) or {})
        self.more = int(detail.get("more", 0))
        self.more_lines = int(detail.get("more_lines", 0))

    def add(self, label: str, value: str, kind: str = "ok", lines: int = 0,
            programme_id: str | None = None) -> None:
        if kind == "fail" and self.fails < MAX_FAIL_ITEMS:
            # Failures first: they are the two rows an operator opens a run
            # for, and the mockup's own history puts them at the top. The
            # programme id is stored with them because "Try failed again" has
            # to be able to REMOVE the row it has just repaired.
            self.session.add(
                RunItem(run_id=self.run_id, label=label, value=value, kind="fail",
                        programme_id=programme_id, position=self.fails)
            )
            self.fails += 1
            return
        if kind == "ok" and self.oks < MAX_OK_ITEMS:
            self.session.add(
                RunItem(run_id=self.run_id, label=label, value=value, kind="ok",
                        programme_id=programme_id, position=100 + self.oks)
            )
            self.oks += 1
            return
        self.more += 1
        self.more_lines += max(0, int(lines))
        self._summarise()

    def _summarise(self) -> None:
        if self.run is not None:
            detail = dict(self.run.detail or {})
            detail["more"] = self.more
            detail["more_lines"] = self.more_lines
            self.run.detail = detail
        row = self.session.scalar(
            select(RunItem).where(
                RunItem.run_id == self.run_id, RunItem.position == SUMMARY_POSITION
            )
        )
        label = f"{nf(self.more)} more programme" + ("s" if self.more != 1 else "")
        value = f"{nf(self.more_lines)} lines"
        if row is None:
            self.session.add(
                RunItem(run_id=self.run_id, label=label, value=value, kind="ok",
                        position=SUMMARY_POSITION)
            )
        else:
            row.label, row.value = label, value


def log_item(session, run_id: int | None, label: str, value: str, kind: str = "ok",
             lines: int = 0, programme_id: str | None = None) -> None:
    if run_id is None:
        return
    RunLog(session, run_id).add(label, value, kind=kind, lines=lines, programme_id=programme_id)


def programme_label(programme: Programme, show: Show | None) -> str:
    """"Siste ferje S2E4" and "Kveldsrunden, 21 Dec" — the mockup's own two
    ways of naming an episode in the history.

    `api/common.py` owns the month names so that there is one list in kvern
    and not two; it is imported here rather than at module scope only to keep
    the crawler's import graph free of Flask blueprints.
    """
    from api.common import day_month

    title = show.title if show is not None else programme.show_id
    if programme.dated and programme.aired_on is not None:
        return f"{title}, {day_month(programme.aired_on)}"
    if programme.season_number is not None and programme.episode_number is not None:
        return f"{title} S{programme.season_number}E{programme.episode_number}"
    if programme.episode_number is not None:
        return f"{title} E{programme.episode_number}"
    return title


# --------------------------------------------------------------------------
# The crawler
# --------------------------------------------------------------------------


class Crawler:
    """One per process. `step()` does ONE unit of work and returns a label
    for it, or None when there is nothing to do.

    A unit is at most one show read, one season read, or one programme — so
    the wanted state is re-read, the heartbeat is written and SIGTERM is
    noticed at least that often, and "Pause stops all requests within one
    programme" is true by construction rather than by a check buried in the
    middle of a fetch.
    """

    def __init__(
        self,
        client: NrkClient,
        *,
        index: IndexWriter | None = None,
        scope=session_scope,
        now=utcnow,
        stop=None,
        log=None,
        on_backup_requested=None,
    ):
        self.client = client
        self._index = index
        self._scope = scope
        self._now = now
        self._stop = stop
        self._log = log or (lambda message: None)
        self.on_backup_requested = on_backup_requested
        self._last_beat = 0.0
        self._field_counter: dict[str, int] = {}
        #: Set by `crawl/checks.py`, so a nightly check is not started twice
        #: within the minute it is due.
        self.last_nightly: datetime | None = None

    # -- the index ----------------------------------------------------------
    @property
    def index(self) -> IndexWriter:
        """Opened on first use and held for the life of the process.

        Tantivy takes a directory lock, so this IS the enforcement of "only
        the crawler writes the index" (design K3). Opening it lazily keeps a
        crawler that never reaches pass 3 from taking the lock at all.
        """
        if self._index is None:
            self._index = IndexWriter(paths.INDEX_DIR)
        return self._index

    def close(self) -> None:
        if self._index is not None:
            self._index.close()
        self.client.close()

    # -- the loop -----------------------------------------------------------
    def run_forever(self, idle_seconds: float = 2.0) -> None:
        while not self.stopping():
            try:
                did = self.step()
            except Stopped:
                return
            except Exception as exc:  # noqa: BLE001 — see below
                # A crawl that dies on one bad answer is a crawl that needs a
                # human every night. Everything a programme can do wrong is
                # already caught per programme; this is the backstop for the
                # rest (a database blip, a full disk), and it is loud and slow
                # rather than silent and fast.
                self._log(f"[kvern-crawler] step failed: {exc!r}")
                self._sleep(idle_seconds * 5)
                continue
            if did is None:
                self._sleep(idle_seconds)

    def stopping(self) -> bool:
        return self._stop is not None and self._stop.is_set()

    def paused(self) -> bool:
        """Has the operator pressed Pause since this long job began?

        A CHECK IS A LONG JOB. `run_check` and `retry_failures` run to the
        end rather than one unit per `step()` — the spec says a check "runs
        first and the crawl then continues" — and they are bounded only by
        2,000 shows and 5,000 programmes: twelve thousand requests, three
        hours at one request a second. Until this existed, Pause did nothing
        at all for that whole time, which is worst for "Check for new"
        because that one is deliberately startable WHILE paused: the operator
        could begin a three-hour run and then have no way to stop it.

        Read from the row rather than cached, because the point is to notice
        a press that happened after the job started.
        """
        if self.stopping():
            return True
        with self._scope() as session:
            return not settings_mod.get_settings(session).crawl_running

    def beat(self, label: str | None = None) -> None:
        """Say "still here" from inside a long job.

        `_beat` was only ever reached from the top of `step()`, so for the
        whole of a check the heartbeat stood still: the page said "Crawler is
        not running" and the mill stopped while kvern was in fact talking to
        NRK, and after 900 s `/_health` went 503 and the container reported
        unhealthy. Both are the quietly-wrong state D157 exists to remove.
        """
        now = time.monotonic()
        if now - self._last_beat < HEARTBEAT_SECONDS:
            return
        self._last_beat = now
        with self._scope() as session:
            row = settings_mod.get_settings(session)
            row.crawler_heartbeat_at = self._now()
            if label is not None:
                row.now_label = label

    def _sleep(self, seconds: float) -> None:
        if self._stop is not None:
            self._stop.wait(seconds)
        else:
            time.sleep(seconds)

    def step(self) -> str | None:
        """One unit of work. The order below IS the priority order."""
        # `checks` imports this module for `Crawler`, so this import is local:
        # the two are one component split by subject (what to fetch / when to
        # fetch it), not two layers.
        from crawl import checks

        with self._scope() as session:
            wanted = read_wanted(session, self._now())
            self._beat(session, wanted)
            if not wanted.trial:
                checks.end_stopped_trial(self, session)

        if wanted.throttled_until and wanted.throttled_until > wanted.now:
            # Nothing to do but wait, and the limiter is what waits. Returning
            # None here keeps the loop from spinning through a 600 s throttle.
            return None

        # The operator pressed something. These run even while the crawl is
        # paused: each is an explicit press on the page that also offers
        # Pause, and refusing one silently would be worse than making the
        # request that was just asked for — which the one limiter covers
        # anyway (spec "One speed limit covers every request to NRK").
        programme_id = self._pending_recheck()
        if programme_id is not None:
            return checks.recheck(self, programme_id)
        if wanted.retry_run is not None:
            return checks.retry_failures(self, wanted.retry_run)
        if wanted.trial:
            return checks.trial(self, wanted.trial)
        if wanted.check_at is not None:
            return checks.run_check(self, "manual", wanted)
        # >>> HOOK FOR `archive/yearly.py` (design K14, "Back up now").
        # The UI writes `settings.backup_requested_at`; this loop reads it and
        # hands it to whoever registered `on_backup_requested`, which is the
        # yearly-archive writer. It lives HERE, in the one process that is
        # allowed to write to `kvern_data`, so the archives and the subtitle
        # files never have two writers (design K2) — and it is a callback
        # rather than a call so that `crawl/` keeps its single
        # responsibility and imports nothing from `archive/`.
        # The callback owns clearing `backup_requested_at` and setting
        # `archive_state`; nothing here touches either.
        if wanted.backup_at is not None and self.on_backup_requested is not None:
            return self.on_backup_requested(wanted.backup_at)

        if not (wanted.started and wanted.running):
            return None

        # Automatic work, which Pause does stop: an operator who pressed it
        # expects kvern to be quiet.
        if checks.nightly_due(self, wanted):
            return checks.run_check(self, "nightly", wanted)
        refetch = checks.next_refetch(self, wanted)
        if refetch is not None:
            return refetch

        return self.crawl_step(wanted)

    # -- the full crawl, one unit at a time ---------------------------------
    def crawl_step(self, wanted: Wanted) -> str | None:
        with self._scope() as session:
            run_id, detail = self._full_run(session)
            letter = self._next_letter(detail)
            need_category_list = "cats" not in detail
            category = None
            if letter is None and not need_category_list:
                category = self._next_listing(session, detail)
            if run_id is None and (letter is not None or need_category_list
                                   or category is not None):
                run_id, detail = self._full_run(session, create=True)

        if letter is not None:
            return self._do_letter(run_id, letter)
        if need_category_list:
            return self._do_category_list(run_id)
        if category is not None:
            return self._do_full_listing(run_id, category)

        unit = self._next_unit(wanted)
        if unit is None:
            with self._scope() as session:
                close_run(session, run_id, now=self._now())
                settings_mod.get_settings(session).now_label = None
            return None
        if run_id is None:
            # Work appeared after the catalogue was finished — a show
            # un-ignored, a category switched back on. It belongs to a NEW
            # full run, which inherits the finished passes so that nothing
            # re-reads 29 letter listings to find one programme.
            with self._scope() as session:
                run_id, detail = self._full_run(session, create=True)
        kind, ident = unit
        if kind == "show":
            return self._do_show(run_id, ident)
        return self.do_programme(run_id, ident)

    # -- pass 1: the letters ------------------------------------------------
    @staticmethod
    def _next_letter(detail: dict) -> str | None:
        done = set(detail.get("letters") or ())
        for letter in shapes.LETTER_KEYS:
            if letter not in done:
                return letter
        return None

    def _do_letter(self, run_id: int | None, letter: str) -> str:
        """One bucket of the A–Z listing: one request.

        The letter is recorded as done AFTER the titles it produced, so a kill
        in between re-reads one listing — which is idempotent, and is not a
        subtitle file.
        """
        try:
            elements = self.client.letter(letter)
        except Stopped:
            raise
        except (FetchError, shapes.ShapeError) as exc:
            return self._letter_failed(run_id, letter, exc)
        new = self.store_titles(elements)
        with self._scope() as session:
            run = session.get(Run, run_id) if run_id is not None else None
            if run is not None:
                detail = dict(run.detail or {})
                detail["letters"] = sorted(set(detail.get("letters") or ()) | {letter})
                detail["titles"] = int(detail.get("titles", 0)) + new
                run.detail = detail
            settings_mod.get_settings(session).now_label = f"Titles under {letter.upper()}"
        return f"letter {letter}: {len(elements)} titles, {new} new"

    def _letter_failed(self, run_id: int | None, letter: str, exc: Exception) -> str:
        """A listing that could not be read: SAY SO, and do not spin on it.

        This used to escape to the loop's backstop, which logged it and asked
        NRK the same question again every ten seconds for ever, while the page
        showed nothing at all (the operator's first trial, 2026-12-23).

        A 4xx means NRK has no such letter: recorded, and the crawl moves on.
        Anything else stops the work. Without the titles there is nothing to
        crawl, and Start, Resume or a new trial continues at this letter.
        """
        status = getattr(exc, "status", None)
        skip = status is not None and 400 <= status < 500 and status != 429
        with self._scope() as session:
            wanted = settings_mod.get_settings(session)
            targets = [session.get(Run, run_id)] if run_id is not None else []
            if wanted.trial_requested:
                targets.append(session.scalar(
                    select(Run).where(Run.kind == "trial", Run.status == "running").limit(1)))
            for run in filter(None, targets):
                log_item(session, run.id, f"Titles under {letter.upper()}", str(exc), kind="fail")
                run.failures += 1
                if not skip and run.kind == "trial":
                    close_run(session, run.id, status="failed", now=self._now())
            if skip:
                run = targets[0] if targets else None
                if run is not None:
                    detail = dict(run.detail or {})
                    detail["letters"] = sorted(set(detail.get("letters") or ()) | {letter})
                    run.detail = detail
            else:
                if wanted.trial_requested:
                    wanted.trial_requested = None
                else:
                    wanted.crawl_running = False
                wanted.now_label = None
        return f"letter {letter} unavailable: {exc}" + ("" if skip else " (stopped)")

    def _upsert_title(self, session, element: shapes.IndexElement) -> bool:
        """A listing entry, as a `Show` (and, for a standalone title, the one
        `Programme` under it).

        A STANDALONE TITLE IS WRAPPED IN A SHOW OF ONE, and two standalone
        programmes with the same title share it: NRK lists "Vinteren 1951"
        twice, once per part, and the library has one row for it. The show
        keeps the FIRST part's own NRK id, so an ignore still survives a
        rebuild of the catalogue (`db/models.py`, "IDS ARE NRK'S OWN").
        """
        if element.kind == "series":
            show = session.get(Show, element.id)
            created = show is None
            if created:
                show = Show(id=element.id, title=element.title, kind="series")
                session.add(show)
            show.title = element.title or show.title
            show.image_url = element.image_url or show.image_url
            return created

        if session.get(Programme, element.id) is not None:
            return False
        show = session.scalar(
            select(Show).where(Show.kind == "program", Show.title == element.title).limit(1)
        )
        if show is None:
            show = Show(
                id=element.id,
                title=element.title,
                kind="program",
                image_url=element.image_url,
                # A standalone title is fully known from the listing: one
                # programme, no seasons. Marking it read here keeps it out of
                # the "shows still to read" half of the estimate (K5).
                last_checked_at=self._now(),
                next_check_at=first_check_at(element.id, self._now()),
                seasons_pending=0,
            )
            session.add(show)
            session.flush()
        session.add(
            Programme(
                id=element.id,
                show_id=show.id,
                title=element.title,
                state="waiting",
                geo_blocked=element.geo_blocked,
            )
        )
        return True

    # -- pass 2: the categories --------------------------------------------
    def _do_category_list(self, run_id: int | None) -> str:
        """NRK's own categories, or the fallback of design K5.

        The category endpoint is the one thing the design marks "not
        confirmed", so its absence is a PLANNED state and not a failure:
        unread titles wait under "Other" and the real category arrives with
        pass 3, where every series answer carries one.
        """
        try:
            pairs = self.client.categories()
        except (FetchError, shapes.ShapeError) as exc:
            with self._scope() as session:
                self._ensure_other(session)
                run = session.get(Run, run_id) if run_id is not None else None
                if run is not None:
                    detail = dict(run.detail or {})
                    detail["cats"] = "gone"
                    detail["cats_note"] = str(exc)
                    run.detail = detail
                log_item(session, run_id, "Category lists", f"unavailable: {exc}", kind="fail")
            return f"category list unavailable ({exc}); titles wait under Other"

        with self._scope() as session:
            added = self._upsert_categories(session, pairs)
            run = session.get(Run, run_id) if run_id is not None else None
            if run is not None:
                detail = dict(run.detail or {})
                detail["cats"] = []
                run.detail = detail
        return f"{len(pairs)} categories ({added} new)"

    def _upsert_categories(self, session, pairs) -> int:
        """New categories go to the BOTTOM of both lists, switched on (spec
        "Categories come from NRK")."""
        existing = {c.id: c for c in session.scalars(select(Category))}
        bottom_search = max((c.search_pos for c in existing.values()), default=-1)
        bottom_crawl = max((c.crawl_pos for c in existing.values()), default=-1)
        added = 0
        for ident, name in pairs:
            row = existing.get(ident)
            if row is None:
                bottom_search += 1
                bottom_crawl += 1
                session.add(
                    Category(id=ident, name=name, search_pos=bottom_search, search_on=True,
                             crawl_pos=bottom_crawl, crawl_on=True)
                )
                added += 1
            elif name:
                row.name = name
        return added

    def _ensure_other(self, session) -> None:
        row = session.get(Category, OTHER_CATEGORY_ID)
        if row is None:
            bottom = session.scalar(
                select(func.max(Category.crawl_pos))
            )
            bottom = -1 if bottom is None else bottom
            session.add(
                Category(id=OTHER_CATEGORY_ID, name=OTHER_CATEGORY_NAME,
                         search_pos=bottom + 1, crawl_pos=bottom + 1)
            )
            session.flush()
        session.execute(
            update(Show).where(Show.category_id.is_(None)).values(category_id=OTHER_CATEGORY_ID)
        )

    @staticmethod
    def _next_listing(session, detail: dict) -> str | None:
        """Any one category's id, while the full listing is unread. All of
        them give the same answer; see `_do_full_listing`."""
        if detail.get("all_titles") or detail.get("cats") == "gone":
            return None
        return session.scalar(
            select(Category.id).where(Category.id != OTHER_CATEGORY_ID).order_by(Category.id).limit(1)
        )

    def _do_full_listing(self, run_id: int | None, category_id: str) -> str:
        """The titles the letters do not have, read ONCE.

        A CATEGORY LISTING IS NOT ABOUT ITS CATEGORY. NRK answers
        `/medium/tv/categories/{id}/indexelements` with the whole catalogue
        whichever id is asked for. Believing it moved all 12,316 shows into
        whatever category was read last (the VPS, 2026-12-23). So nothing here
        sets a category; that comes from each title's own page, in pass 3.

        It is still worth its one request: titles that start with a digit are
        in no letter, and they are in here.
        """
        try:
            elements = self.client.category_elements(category_id)
        except (FetchError, shapes.ShapeError) as exc:
            with self._scope() as session:
                self._listing_read(session, run_id)
                log_item(session, run_id, "The full title list", f"unavailable: {exc}", kind="fail")
            return f"full listing unavailable: {exc}"
        new = self.store_titles(elements, only_new=True)
        with self._scope() as session:
            self._listing_read(session, run_id)
            settings_mod.get_settings(session).now_label = "The full title list"
        return f"full listing: {len(elements)} titles, {new} new"

    def _listing_read(self, session, run_id: int | None) -> None:
        run = session.get(Run, run_id) if run_id is not None else None
        if run is not None:
            run.detail = {**(run.detail or {}), "all_titles": True}
        # A title whose page is unread has no category yet, and waits under
        # "Other" rather than being invisible to a crawl that works through
        # categories.
        self._ensure_other(session)

    def store_titles(self, elements, *, only_new: bool = False) -> int:
        """A listing's titles, in several transactions.

        ONE TRANSACTION TOOK TWO MINUTES on the VPS, and with no heartbeat in
        that time the page said "Crawler is not running". A kill in between
        re-reads one listing, which is idempotent.
        """
        if only_new:
            with self._scope() as session:
                known = set(session.scalars(select(Show.id))) | set(session.scalars(select(Programme.id)))
            elements = [e for e in elements if e.id not in known]
        new = 0
        for at in range(0, len(elements), TITLES_PER_COMMIT):
            with self._scope() as session:
                new += sum(1 for element in elements[at:at + TITLES_PER_COMMIT]
                           if self._upsert_title(session, element))
            self.beat()
        return new

    def _repair_categories(self, session, run: Run) -> None:
        """Undo what believing the category listings did, once, at boot.

        Recognised by `cats` being a list with ids in it, which only that
        version wrote. Every category is suspect, so all go back to "Other"
        and are read again from the title's own page: a series by opening it
        again, a single programme by finishing it again, which takes its
        subtitles from disk and costs one request. No subtitle is lost and
        search keeps working meanwhile.
        """
        self._ensure_other(session)
        session.execute(update(Show).values(category_id=OTHER_CATEGORY_ID))
        session.execute(update(Show).where(Show.kind == "series").values(last_checked_at=None))
        single = select(Show.id).where(Show.kind == "program")
        session.execute(
            update(Programme)
            .where(Programme.show_id.in_(single), Programme.last_checked_at.isnot(None))
            .values(state="waiting", last_checked_at=None)
            .execution_options(synchronize_session=False)
        )
        # "Other" was made first on a crawl with no category list, so it stood
        # above every real category in both orders.
        other = session.get(Category, OTHER_CATEGORY_ID)
        other.crawl_pos = (session.scalar(select(func.max(Category.crawl_pos))) or 0) + 1
        other.search_pos = (session.scalar(select(func.max(Category.search_pos))) or 0) + 1
        run.detail = {**(run.detail or {}), "cats": [], "all_titles": True}
        log_item(session, run.id, "Categories", "were wrong, read again from each title's page")

    def _set_category(self, session, show: Show, category_id: str | None, name: str | None) -> None:
        """From the title's own page. The index carries the category, so lines
        already in it move along (design K4)."""
        if not category_id:
            return
        self._ensure_category(session, category_id, name)
        moved = show.category_id not in (None, category_id)
        show.category_id = category_id
        if moved:
            for programme in session.scalars(
                select(Programme).where(Programme.show_id == show.id, Programme.line_count > 0)
            ).all():
                self._reindex_from_disk(programme, show)

    # -- pass 3: shows, seasons, programmes ---------------------------------
    def _next_unit(self, wanted: Wanted, rotate: int = 0) -> tuple[str, str] | None:
        """What to fetch next, in the operator's crawl order.

        READ FRESH EVERY TIME, which is the point: reordering the categories
        or switching one off changes the answer on the very next call, with
        nothing cached to go stale (spec "Reorder during the crawl", criterion
        30).

        Within a category, unread SHOWS come before waiting programmes. A show
        read is one or two requests and it is what makes the total stop being
        an estimate, so paying for a category's catalogue first buys an honest
        finish time for the hours of subtitles that follow it.
        """
        order = list(wanted.crawl_order)
        if rotate and order:
            order = order[rotate % len(order):] + order[: rotate % len(order)]
        with self._scope() as session:
            # SERIES OF UNKNOWN CATEGORY ARE OPENED FIRST. No listing says
            # which category a title is in, so until its page is read the
            # operator's order has nothing to act on. One request each; its
            # seasons and episodes then wait for their category's turn.
            if OTHER_CATEGORY_ID in order:
                show_id = session.scalar(
                    select(Show.id)
                    .where(Show.category_id == OTHER_CATEGORY_ID, Show.kind == "series",
                           Show.ignored.is_(False), Show.last_checked_at.is_(None))
                    .order_by(Show.id).limit(1)
                )
                if show_id is not None:
                    return ("show", show_id)
            for category_id in order:
                show_id = session.scalar(
                    select(Show.id)
                    .where(
                        Show.category_id == category_id,
                        Show.ignored.is_(False),
                        or_(Show.last_checked_at.is_(None), Show.seasons_pending > 0),
                    )
                    .order_by(Show.id)
                    .limit(1)
                )
                if show_id is not None:
                    return ("show", show_id)
                programme_id = session.scalar(
                    select(Programme.id)
                    .join(Show, Show.id == Programme.show_id)
                    .where(
                        Show.category_id == category_id,
                        Show.ignored.is_(False),
                        Programme.ignored.is_(False),
                        Programme.state == "waiting",
                    )
                    .order_by(Programme.show_id, Programme.id)
                    .limit(1)
                )
                if programme_id is not None:
                    return ("programme", programme_id)
        return None

    def _do_show(self, run_id: int | None, show_id: str) -> str:
        """Decide in a transaction, fetch outside it.

        The decision is three columns; the fetch is a second on the wire. A
        request made inside an open transaction would hold a Postgres
        snapshot for the whole of it, every programme, all day.
        """
        with self._scope() as session:
            show = session.get(Show, show_id)
            if show is None:
                return f"show {show_id} vanished"
            title = show.title
            first = show.last_checked_at is None
            season_row_id = season_nrk_id = None
            if not first:
                season = session.scalar(
                    select(Season)
                    .where(Season.show_id == show_id, Season.fetched.is_(False))
                    .order_by(Season.sort_index, Season.id)
                    .limit(1)
                )
                if season is None:
                    # `seasons_pending` disagreed with the rows. The rows win.
                    show.seasons_pending = 0
                    return f"show {show_id}: nothing left to read"
                season_row_id, season_nrk_id = season.id, season.nrk_id

        if first:
            return self._read_series(run_id, show_id, title)
        return self._read_season(run_id, show_id, title, season_row_id, season_nrk_id)

    def _read_series(self, run_id: int | None, show_id: str, title: str) -> str:
        try:
            info = self.client.series(show_id)
        except (FetchError, shapes.ShapeError) as exc:
            with self._scope() as session:
                show = session.get(Show, show_id)
                if show is not None:
                    # Marked read so the loop moves on. The failure is in the
                    # history and the next check tries it again.
                    show.last_checked_at = self._now()
                    show.seasons_pending = 0
                log_item(session, run_id, title, str(exc), kind="fail")
                run = session.get(Run, run_id) if run_id is not None else None
                if run is not None:
                    run.failures += 1
            return f"show {show_id} failed: {exc}"

        with self._scope() as session:
            show = session.get(Show, show_id)
            if show is None:
                return f"show {show_id} vanished"
            show.title = info.title or show.title
            show.series_type = info.series_type
            show.description = info.description or show.description
            show.image_url = info.image_url or show.image_url
            show.original_title = info.original_title or show.original_title
            self._set_category(session, show, info.category_id, info.category_name)

            known = {
                s.nrk_id: s
                for s in session.scalars(select(Season).where(Season.show_id == show_id))
            }
            for ref in info.seasons:
                row = known.get(ref.id)
                if row is None:
                    row = Season(
                        id=f"{show_id}|{ref.id}"[:192],
                        show_id=show_id,
                        nrk_id=ref.id,
                        title=ref.title,
                        number=ref.number,
                        sort_index=ref.sort_index,
                    )
                    session.add(row)
                    known[ref.id] = row
                else:
                    row.title = ref.title or row.title
                    row.number = ref.number if ref.number is not None else row.number
                    row.sort_index = ref.sort_index
            session.flush()

            if info.episodes:
                # `sequential`: the episodes came with the series, so there is
                # nothing left to ask for (design, "NRK facts").
                for episode in info.episodes:
                    season_row = known.get(episode.season_id or "")
                    self._upsert_programme(
                        session, show, episode, season_row.id if season_row else None
                    )
                for row in known.values():
                    row.fetched = True
                show.seasons_pending = 0
            else:
                show.seasons_pending = sum(1 for row in known.values() if not row.fetched)
            show.last_checked_at = self._now()
            if show.next_check_at is None:
                show.next_check_at = first_check_at(show_id, self._now())
            recompute_show(session, show)
            settings_mod.get_settings(session).now_label = show.title
            episodes, pending = len(info.episodes), show.seasons_pending
        return f"show {show_id}: {episodes} episodes, {pending} seasons to read"

    def _read_season(
        self,
        run_id: int | None,
        show_id: str,
        title: str,
        season_row_id: str,
        season_nrk_id: str,
    ) -> str:
        try:
            episodes = self.client.season(show_id, season_nrk_id)
        except (FetchError, shapes.ShapeError) as exc:
            with self._scope() as session:
                season = session.get(Season, season_row_id)
                if season is not None:
                    season.fetched = True
                log_item(session, run_id, f"{title} {season_nrk_id}", str(exc), kind="fail")
                run = session.get(Run, run_id) if run_id is not None else None
                if run is not None:
                    run.failures += 1
                self._recount_seasons(session, show_id)
            return f"season {show_id}/{season_nrk_id} failed: {exc}"

        with self._scope() as session:
            show = session.get(Show, show_id)
            season = session.get(Season, season_row_id)
            if show is None or season is None:
                return f"season {season_row_id} vanished"
            for episode in episodes:
                self._upsert_programme(session, show, episode, season.id)
            season.fetched = True
            self._recount_seasons(session, show_id)
            recompute_show(session, show)
            settings_mod.get_settings(session).now_label = f"{show.title} {season_nrk_id}"
        return f"season {show_id}/{season_nrk_id}: {len(episodes)} episodes"

    @staticmethod
    def _recount_seasons(session, show_id: str) -> None:
        """`seasons_pending` from the rows, not from arithmetic on itself: it
        is what the estimate of the total reads (K5), and a counter that
        drifts would make "about 96 300 programmes" quietly wrong for ever."""
        show = session.get(Show, show_id)
        if show is None:
            return
        show.seasons_pending = int(
            session.scalar(
                select(func.count())
                .select_from(Season)
                .where(Season.show_id == show_id, Season.fetched.is_(False))
            )
            or 0
        )

    def _ensure_category(self, session, category_id: str, name: str | None) -> None:
        row = session.get(Category, category_id)
        if row is not None:
            if name:
                row.name = name
            return
        bottom = session.scalar(select(func.max(Category.crawl_pos)))
        bottom = -1 if bottom is None else bottom
        session.add(
            Category(id=category_id, name=name or category_id,
                     search_pos=bottom + 1, crawl_pos=bottom + 1)
        )
        session.flush()

    def _upsert_programme(
        self, session, show: Show, episode: shapes.EpisodeInfo, season_id: str | None
    ) -> Programme:
        """One episode, from a listing.

        THE STATE IS SETTLED HERE WHEN IT CAN BE (design K5): Norway-only,
        expired and upcoming episodes are finished the moment the listing is
        parsed, and cost no further request.
        """
        programme = session.get(Programme, episode.id)
        if programme is None:
            programme = Programme(id=episode.id, show_id=show.id, state="waiting", line_count=0)
            session.add(programme)
        programme.show_id = show.id
        if season_id:
            programme.season_id = season_id
        programme.title = episode.title or programme.title
        programme.original_title = episode.original_title or programme.original_title
        if episode.season_number is not None:
            programme.season_number = episode.season_number
        if episode.episode_number is not None:
            programme.episode_number = episode.episode_number
        programme.dated = episode.dated
        programme.aired_on = episode.aired_on or programme.aired_on
        programme.year = episode.year or programme.year
        programme.duration_seconds = episode.duration_seconds or programme.duration_seconds
        programme.geo_blocked = episode.geo_blocked
        programme.available_from = episode.available_from or programme.available_from
        programme.available_to = episode.available_to or programme.available_to

        was_expired = programme.state == "expired"
        programme.state = episode_state(programme, episode)
        if programme.line_count and (programme.state == "expired") != was_expired:
            # The programme keeps its subtitles (spec "An expired programme
            # keeps its subtitles") but the index carries `exp` as a FILTER,
            # so the change has to reach it — from the stored file, with no
            # request to NRK.
            self._reindex_from_disk(programme, show)
        return programme

    # -- one programme ------------------------------------------------------
    def do_programme(self, run_id: int | None, programme_id: str, *, force: bool = False) -> str:
        """The unit of work and the unit of progress.

        `force` is what a check and "Check again" pass: re-ask NRK about a
        programme that is already finished, instead of reusing what is on
        disk.
        """
        with self._scope() as session:
            programme = session.get(Programme, programme_id)
            if programme is None:
                return f"programme {programme_id} vanished"
            show = session.get(Show, programme.show_id)
            if (show is not None and show.ignored) or programme.ignored:
                # Spec "Ignored shows are not fetched". The row stays
                # `waiting`, so whatever was missed is fetched as soon as the
                # ignore ends — by the crawl, or by the next check.
                return f"{programme_id} is ignored"
            label = programme_label(programme, show)
            standalone = show is not None and show.kind == "program"
            # THE RESUME RULE of the module docstring, and the one column that
            # states it exactly. `last_checked_at` is written by `_finish` and
            # `_fail` and by nothing else, so NULL means "this programme has
            # never been finished" — which is the only case in which files on
            # `kvern_data` are an interrupted attempt rather than a stored
            # answer. (`subtitle_fetched_at IS NULL` is NOT the same test: a
            # programme that finished as "no subtitles" has that column NULL
            # too, and reusing its stored track list would make every later
            # check silently re-read a month-old answer instead of asking
            # whether NRK has added subtitles since.)
            reuse = programme.last_checked_at is None and not force
            title = programme.title
            original = programme.original_title or (show.original_title if show else None)
            fallback_title = show.title if show else title
            settings_mod.get_settings(session).now_label = label

        try:
            return self._fetch_programme(
                run_id,
                programme_id,
                label=label,
                standalone=standalone,
                reuse=reuse,
                title=title or fallback_title,
                original=original,
            )
        except Stopped:
            raise
        except (FetchError, shapes.ShapeError, SubtitleError, OSError, ValueError) as exc:
            return self._fail(run_id, programme_id, label, exc)

    def _fetch_programme(
        self,
        run_id: int | None,
        programme_id: str,
        *,
        label: str,
        standalone: bool,
        reuse: bool,
        title: str,
        original: str | None,
    ) -> str:
        if standalone:
            # A title that is not a series has no season listing, so its own
            # programme endpoint IS its catalogue entry — and the place a
            # Norway-only or expired standalone is recognised for free.
            episode, category_id, category_name, description = self.client.program(programme_id)
            with self._scope() as session:
                programme = session.get(Programme, programme_id)
                show = session.get(Show, programme.show_id)
                self._set_category(session, show, category_id, category_name)
                show.description = description or show.description
                self._upsert_programme(session, show, episode, None)
                settled = programme.state
                title = programme.title or title
                original = programme.original_title or show.original_title or original
                recompute_show(session, show)
            # `subtitled` here only means "kvern already holds lines", which
            # is not an answer to finish with: doing so wrote a line count of
            # 0 over a good programme on every "Check again".
            if settled not in ("waiting", "subtitled"):
                return self._finish(run_id, programme_id, label, settled, 0)

        raw = store.read_tracks(programme_id) if reuse else None
        if raw is None:
            manifest = self.client.manifest(programme_id)
            raw = manifest.raw or {}
            store.store_tracks(programme_id, raw)
            tracks, playable, reason = manifest.tracks, manifest.playable, manifest.reason
        else:
            # Resumed. The manifest was already stored, so it is not asked for
            # again, and it is read back through `parse_manifest` so there is
            # no second reading of NRK's shape anywhere in kvern.
            if "nonPlayable" in raw:
                restored = shapes.parse_manifest(
                    {"id": programme_id, "playability": "nonPlayable", **raw}
                )
                tracks, playable, reason = [], False, restored.reason
            else:
                tracks, playable, reason = tracks_from_raw(raw, programme_id), True, None

        if not playable:
            return self._finish(
                run_id, programme_id, label, MANIFEST_STATE.get(reason or "none", "none"), 0
            )

        track = shapes.choose_track(tracks)
        if track is None:
            return self._finish(run_id, programme_id, label, "none", 0)

        stored = store.read_original(programme_id) if reuse else None
        data = stored if stored is not None else self.client.subtitle(track.url)

        # READ IT BEFORE KEEPING IT. Spec "Unexpected answer": "nothing is
        # stored from it, and the failure is recorded with that reason". NRK
        # answering 200 with an HTML apology is the failure that looks most
        # like a success, and storing those bytes first would leave a file on
        # `kvern_data` that every later rebuild would try to parse again —
        # and would make the resume rule above reuse rubbish rather than
        # fetch the real thing.
        cues = parse_vtt(data.decode("utf-8", "replace"))
        if not cues:
            # An empty file is the same shape of failure, and must never be
            # stored as "no subtitles".
            raise SubtitleError("subtitle file was empty")

        sha = (
            hashlib.sha256(data).hexdigest()
            if stored is not None
            else store.store_original(programme_id, data)
        )

        return self._finish(
            run_id,
            programme_id,
            label,
            "subtitled",
            len(cues),
            cues=cues,
            sha=sha,
            track=track,
            language=written_standard(line_texts(cues)),
            translated=translation_state(tracks, original, title),
        )

    def _finish(
        self,
        run_id: int | None,
        programme_id: str,
        label: str,
        state: str,
        lines: int,
        *,
        cues=None,
        sha: str | None = None,
        track=None,
        language: str | None = None,
        translated: str | None = None,
    ) -> str:
        """The result and the state, in ONE transaction, with the index
        committed just before it.

        COMMIT PER PROGRAMME, MEASURED. Committing every programme costs 115
        ms against 11 ms when ten are batched (40 programmes of 400 lines, on
        this machine) — about 104 ms more. At the default 1 request per
        second a programme is already two seconds of deliberate waiting, so
        that is 5% of the crawl, and it buys two things batching cannot: the
        lines are searchable the moment the programme is done, and a kill can
        never lose index entries for a programme the database already calls
        finished (there is no `indexed_at` column, and inventing one would be
        a second progress record to disagree with the first).
        """
        now = self._now()
        with self._scope() as session:
            programme = session.get(Programme, programme_id)
            if programme is None:
                return f"programme {programme_id} vanished"
            show = session.get(Show, programme.show_id)

            was_expired = programme.state == "expired"
            programme.state = state
            programme.last_checked_at = now
            programme.last_run_id = run_id
            programme.recheck_requested_at = None
            # DISARMED FIRST, RE-ARMED ONLY ON A CHANGE. The week-later
            # refetch is "this programme is due", and the queue of due
            # programmes is drained by asking for the next due one — so a
            # finished programme that left its own due date in the past would
            # be handed back for ever. (It did: a programme that expired
            # between the first fetch and the refetch never reached the
            # `subtitled` branch below, and the check looped on it.)
            programme.refetch_after = None
            if state != "failed":
                programme.fail_reason = None
            if state == "subtitled":
                if track is not None:
                    programme.subtitle_url = track.url
                    programme.subtitle_label = track.label
                changed = programme.subtitle_sha256 != sha
                programme.subtitle_sha256 = sha
                programme.subtitle_fetched_at = now
                programme.line_count = lines
                programme.language = language
                programme.translated = translated or "unknown"
                if changed:
                    # Design K13's week-later refetch: a file that did not
                    # change has not earned a second look.
                    programme.refetch_after = now + timedelta(days=REFETCH_AFTER_DAYS)

            if cues is not None:
                # The index, from the row as it now is, inside the same
                # transaction and before it commits — the order the module
                # docstring sets out.
                self.index.replace_programme(programme_id, line_docs(programme, show, cues))
                self.index.commit()
            elif programme.line_count and (state == "expired") != was_expired:
                # A programme kvern already holds the subtitles for, which NRK
                # now reports as expired (or available again). The TEXT has
                # not changed, but `exp` is a filter the index carries, so the
                # entries are rewritten from the stored file — no request, and
                # the original is never touched (spec "An expired programme
                # keeps its subtitles").
                self._reindex_from_disk(programme, show)

            if show is not None:
                recompute_show(session, show)
            run = session.get(Run, run_id) if run_id is not None else None
            if run is not None:
                run.programmes_done += 1
                run.lines_added += lines
                value = f"{nf(lines)} lines" if lines else STATE_WORD.get(state, state)
                RunLog(session, run_id).add(label, value, lines=lines, programme_id=programme_id)
            self._grow_field(session, show)
            settings_mod.get_settings(session).now_label = label
        return f"{programme_id}: {state}" + (f", {lines} lines" if lines else "")

    def _fail(self, run_id: int | None, programme_id: str, label: str, exc: BaseException) -> str:
        reason = str(exc) or exc.__class__.__name__
        with self._scope() as session:
            programme = session.get(Programme, programme_id)
            if programme is None:
                return f"programme {programme_id} vanished"
            show = session.get(Show, programme.show_id)
            programme.state = "failed"
            programme.fail_reason = reason[:500]
            programme.fail_count += 1
            programme.last_checked_at = self._now()
            programme.last_run_id = run_id
            programme.recheck_requested_at = None
            # Same reason as in `_finish`: a due date left in the past is a
            # programme the check hands itself back for ever. A failure is
            # retried by the next check or by "Try failed again", not by the
            # refetch queue.
            programme.refetch_after = None
            if show is not None:
                recompute_show(session, show)
            run = session.get(Run, run_id) if run_id is not None else None
            if run is not None:
                run.failures += 1
                run.programmes_done += 1
                RunLog(session, run_id).add(
                    label, reason[:200], kind="fail", programme_id=programme_id
                )
            self._grow_field(session, show)
            settings_mod.get_settings(session).now_label = label
        self._log(f"[kvern-crawler] {programme_id}: {reason}")
        return f"{programme_id} failed: {reason}"

    # -- the index, from what is already on disk ----------------------------
    def _reindex_from_disk(self, programme: Programme, show: Show | None) -> int:
        """Rewrite a programme's index entries from the stored original.

        For when an attribute the index CARRIES changes without the text
        changing — a programme expiring, a show moving category (K4's "its
        entries are replaced"). No request, and the original is never touched.
        """
        data = store.read_original(programme.id)
        if data is None:
            return 0
        try:
            cues = parse_vtt(data.decode("utf-8", "replace"))
        except SubtitleError:
            return 0
        n = self.index.replace_programme(programme.id, line_docs(programme, show, cues))
        self.index.commit()
        return n

    # -- the map of the crawl (design K12) ----------------------------------
    def _grow_field(self, session, show: Show | None, force: bool = False) -> None:
        if show is None or not show.category_id:
            return
        category_id = show.category_id
        seen = self._field_counter.get(category_id, FIELD_EVERY) + 1
        if not force and seen < FIELD_EVERY:
            self._field_counter[category_id] = seen
            return
        self._field_counter[category_id] = 0

        category = session.get(Category, category_id)
        if category is None:
            return
        rows = session.execute(
            select(Programme.state, Programme.line_count)
            .join(Show, Show.id == Programme.show_id)
            .where(Show.category_id == category_id, Programme.state != "waiting")
        ).all()
        counts: dict[str, int] = {}
        for state, line_count in rows:
            key = field_map.legend_key(state, bool(line_count))
            # A square is only ever decided for a FINISHED programme (K12:
            # "a square never changes after it appears"). The query above
            # already excludes `waiting`; this is the second lock on the same
            # door, because `legend_key` now has a key for it.
            if key and key != "w":
                counts[key] = counts.get(key, 0) + 1
        category.cells = field_map.grow(category.cells, sum(counts.values()), counts)

    # -- odds and ends ------------------------------------------------------
    def _full_run(self, session, create: bool = False) -> tuple[int | None, dict]:
        """The full crawl's run id and the progress of passes 1 and 2.

        ADOPTED, NOT RESTARTED. The `detail` of the NEWEST full run — open or
        finished — is where the letters and categories already read are
        recorded, so a kill during the letters continues at the next letter
        instead of reading all thirty again, and a crawl that FINISHED does
        not read the whole catalogue again the moment one more programme
        appears. (Without that second half the loop re-read 29 letter
        listings every time it ran out of work, for ever; refreshing the
        catalogue is the nightly check's job, design K13.)

        Returns `(None, detail)` when there is no open run and `create` is
        false, so a crawl with nothing to do opens no row at all.
        """
        run = session.scalar(
            select(Run).where(Run.kind == "full").order_by(Run.started_at.desc()).limit(1)
        )
        detail = dict(run.detail or {}) if run is not None else {}
        if run is not None and run.status == "running":
            return run.id, detail
        if not create:
            return None, detail
        fresh = open_run(session, "full", detail=detail or {"letters": []}, now=self._now())
        return fresh.id, dict(fresh.detail or {})

    def _pending_recheck(self) -> str | None:
        with self._scope() as session:
            return session.scalar(
                select(Programme.id)
                .where(Programme.recheck_requested_at.isnot(None))
                .order_by(Programme.recheck_requested_at)
                .limit(1)
            )

    def _beat(self, session, wanted: Wanted) -> None:
        now = time.monotonic()
        if now - self._last_beat < HEARTBEAT_SECONDS:
            return
        self._last_beat = now
        settings_mod.get_settings(session).crawler_heartbeat_at = wanted.now

    def note_throttle(self, until: datetime, seconds: int) -> None:
        """The `on_throttle` hook of `nrk/client.py`.

        Writes the one value every request waits for and the history row the
        operator reads (spec "NRK asks to slow down"). The limiter has already
        been told, so this failing cannot make kvern impolite — only quiet
        about it.
        """
        with self._scope() as session:
            s = settings_mod.get_settings(session)
            if s.throttled_until is None or s.throttled_until < until:
                s.throttled_until = until
            run = open_run(
                session,
                "throttle",
                note=f"NRK asked to slow down for {seconds} s, "
                f"continues at {until.strftime('%H:%M')}",
                detail={"seconds": seconds, "until": until.isoformat()},
                now=self._now(),
            )
            run.status = "done"
            run.finished_at = self._now()
        self._log(f"[kvern-crawler] NRK asked to slow down for {seconds} s")

    def adopt(self) -> None:
        """Tidy up after a kill, once, at boot.

        A run left `running` by a SIGKILL would print "running" in the history
        for ever (`api/crawler_api.py` prints exactly that for a run with no
        `finished_at`). The two exceptions are resumable and are adopted
        rather than closed: the full crawl, and a trial that is still wanted.
        """
        with self._scope() as session:
            trial_wanted = settings_mod.get_settings(session).trial_requested
            for run in session.scalars(select(Run).where(Run.status == "running")):
                if run.kind == "full" and (run.detail or {}).get("cats") == "gone":
                    # "GONE" WAS PERHAPS ONLY "UNREADABLE". A deploy is when a
                    # corrected parser arrives, so the category list is asked
                    # for once more: one request per restart, and without it
                    # the operator's category order never takes effect.
                    run.detail = {k: v for k, v in run.detail.items()
                                  if k not in ("cats", "cats_note")}
                if run.kind == "full" or (run.kind == "trial" and trial_wanted):
                    continue
                run.status = "stopped"
                run.finished_at = self._now()
            newest = session.scalar(
                select(Run).where(Run.kind == "full").order_by(Run.started_at.desc()).limit(1)
            )
            cats = (newest.detail or {}).get("cats") if newest is not None else None
            if isinstance(cats, list) and cats:
                self._repair_categories(session, newest)
            settings_mod.get_settings(session).now_label = None


def _detail_of(session, run_id: int | None) -> dict:
    if run_id is None:
        return {}
    run = session.get(Run, run_id)
    return dict(run.detail or {}) if run is not None else {}
