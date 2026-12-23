"""
crawl/checks.py — everything that asks NRK a second time (design K13).

SIX THINGS, ONE LIMITER, ONE HISTORY:

  * the NIGHTLY CHECK at the set time (03:00 by default) and the MANUAL one
    behind "Check for new" — the title lists, then the shows that are new,
    still running or have upcoming episodes, plus a thirty-first of all the
    others;
  * the WEEK-LATER REFETCH of subtitles that were new when they were first
    taken, because live subtitles are often corrected;
  * the MONTHLY RECHECK of Norway-only shows, which is the "thirty-first of
    all the others" above, spread so that every such show is looked at at
    least once in any 31 days;
  * "CHECK AGAIN" on one episode, which the show page asks for by writing
    `programmes.recheck_requested_at` and reads back off `recheck_result`;
  * "TRY FAILED AGAIN", which repairs the run it is pointed at rather than
    merely recording a second attempt elsewhere — the operator's measure of
    success is the "2 failed" leaving THAT row;
  * the TRIAL of N programmes spread over all categories, which is step 2 of
    the migration plan and the thing that checks design K9's translation rule
    against real data before 150,000 programmes are crawled on it.

WHY THE SPREAD IS A DATE AND NOT A MODULO. `Show.next_check_at` is set to
31 days ahead whenever a show is checked, and a new show is given a date
between today and 31 days out derived from its own id. Every night's due set
is therefore about a thirty-first of the catalogue, and the guarantee the
spec asks for — "every Norway-only show is checked at least once in any 31
days" — is true of each show individually, with no global schedule anyone has
to keep in step with the number of rows.

EVERY ONE OF THESE WRITES A `Run` (spec "Every run is kept in a history"),
with `RunItem` details capped by `runner.RunLog`: the history says "35 more
programmes", it does not keep 35,000 rows.

A CHECK RUNS EVEN WHILE A FULL CRAWL IS UNFINISHED, and the crawl then
continues: nothing here touches the full crawl's own `Run` row or its pass
progress, so the next `Crawler.step()` carries on exactly where it was.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, or_, select

import settings as settings_mod
from crawl.runner import (
    OTHER_CATEGORY_ID,
    SPREAD_DAYS,
    Crawler,
    Wanted,
    close_run,
    log_item,
    open_run,
)
from db.models import Programme, Run, RunItem, Season, Show
from nrk import shapes
from nrk.client import FetchError
from nrk.limiter import as_utc

#: A show whose newest episode aired within this many days is "still
#: running" and is checked every night. Three months: a Norwegian season is
#: typically weekly for 8–12 weeks, so this covers the gap between two
#: seasons of the same series without checking a 2008 series nightly for ever.
RUNNING_DAYS = 90

#: How long after its time a missed nightly check still runs. Long enough to
#: survive a restart or a 600 s throttle at 03:00, short enough that a
#: crawler started at noon does not immediately run "last night's" check.
NIGHTLY_WINDOW = timedelta(hours=3)

#: How many shows one check re-reads. A check is meant to finish before the
#: morning, and at 1 request per second a show costs 1–3 requests; the rest
#: stay due and are taken by the next one, because `next_check_at` is only
#: moved for the shows actually read.
MAX_SHOWS_PER_CHECK = 2000

#: How many programmes one check fetches. Same reasoning, and the same
#: consequence: what is left stays `waiting` and the crawl picks it up.
MAX_PROGRAMMES_PER_CHECK = 5000


# --------------------------------------------------------------------------
# When
# --------------------------------------------------------------------------


def _parse_time(value: str) -> tuple[int, int]:
    try:
        hours, minutes = str(value).split(":")
        return max(0, min(23, int(hours))), max(0, min(59, int(minutes)))
    except (AttributeError, TypeError, ValueError):
        return 3, 0


def nightly_due(crawler: Crawler, wanted: Wanted) -> bool:
    """Whether tonight's check is owed, right now.

    THE BASELINE IS THE LAST NIGHTLY RUN, or — when there has never been one
    — the first full crawl. Without that second half, pressing Start at any
    time after 03:00 would fire a whole catalogue check in the same minute,
    which is not what "a check every night at the set time" means to the
    person who just pressed Start.
    """
    if not wanted.nightly:
        return False
    hours, minutes = _parse_time(wanted.nightly_time)
    # THE OPERATOR'S CLOCK, NOT UTC. "03:00" on the settings page means three
    # in the morning where the operator is; computing it in UTC fired it at
    # 04:00 or 05:00 Norwegian time, with the page still saying 03:00. The
    # container's zone is `TZ` in kvern/compose.yaml — one value, one file,
    # and `astimezone()` with no argument is exactly "whatever that is".
    local = wanted.now.astimezone()
    due = local.replace(hour=hours, minute=minutes, second=0, microsecond=0)
    if local < due or local - due > NIGHTLY_WINDOW:
        return False
    due = due.astimezone(timezone.utc)
    with crawler._scope() as session:
        last = session.scalar(
            select(func.max(Run.started_at)).where(Run.kind == "nightly")
        )
        if last is None:
            last = session.scalar(select(func.min(Run.started_at)).where(Run.kind == "full"))
    last = as_utc(last)
    if last is None:
        return False
    return due > last


# --------------------------------------------------------------------------
# The check itself
# --------------------------------------------------------------------------


def run_check(crawler: Crawler, kind: str, wanted: Wanted) -> str:
    """One whole check: the title lists, the chosen shows, their new
    programmes, and the week-later refetches that have come due.

    It runs to the end rather than one unit per `step()` because the spec
    says a check "runs first and the crawl then continues" — but it asks
    `crawler.stopping()` between programmes, so SIGTERM still lands inside one
    programme and the run is closed as `stopped` rather than left `running`.
    """
    now = crawler._now()
    with crawler._scope() as session:
        s = settings_mod.get_settings(session)
        # Cleared at the START: the Run row below is the record that it was
        # asked for, and leaving the wish set would run the check again on
        # the very next step.
        s.check_requested_at = None
        run_id = open_run(session, kind, detail={"shows": 0}, now=now).id

    titles = _read_titles(crawler, run_id)
    shows = _due_shows(crawler, wanted, now)
    read = 0
    for show_id in shows[:MAX_SHOWS_PER_CHECK]:
        # PAUSE, not just SIGTERM. A check can be twelve thousand requests
        # long; before `paused()` existed, pressing Pause during one did
        # nothing until it ended. `beat()` for the same reason: without it
        # the page said the crawler was not running for the whole of a check.
        crawler.beat(f"checking {show_id}")
        if crawler.paused():
            break
        _check_show(crawler, run_id, show_id, now)
        read += 1

    fetched = _fetch_pending(crawler, run_id, wanted)
    refetched = _refetch_due(crawler, run_id, wanted, now, limit=MAX_PROGRAMMES_PER_CHECK)

    with crawler._scope() as session:
        run = session.get(Run, run_id)
        if run is not None:
            detail = dict(run.detail or {})
            detail.update({"shows": read, "titles": titles, "refetched": refetched})
            run.detail = detail
        close_run(session, run_id, "stopped" if crawler.paused() else "done", now=now)
        settings_mod.get_settings(session).now_label = None
    crawler.last_nightly = now
    return (
        f"{kind} check: {titles} new titles, {read} shows, "
        f"{fetched} programmes, {refetched} refetched"
    )


def _read_titles(crawler: Crawler, run_id: int) -> int:
    """Pass 1 again — the only way a brand-new SHOW is ever noticed (design
    K13, "read the title lists")."""
    new = 0
    for letter in shapes.LETTER_KEYS:
        if crawler.paused():
            break
        try:
            elements = crawler.client.letter(letter)
        except (FetchError, shapes.ShapeError) as exc:
            with crawler._scope() as session:
                log_item(session, run_id, f"Titles under {letter.upper()}", str(exc), kind="fail")
                run = session.get(Run, run_id)
                if run is not None:
                    run.failures += 1
            continue
        new += crawler.store_titles(elements)
    # The titles no letter has (`Crawler._do_full_listing`).
    with crawler._scope() as session:
        category = crawler._next_listing(session, {})
    if category is not None and not crawler.paused():
        try:
            new += crawler.store_titles(crawler.client.category_elements(category), only_new=True)
        except (FetchError, shapes.ShapeError) as exc:
            with crawler._scope() as session:
                log_item(session, run_id, "The full title list", str(exc), kind="fail")
    with crawler._scope() as session:
        # A new single programme has no category until it is fetched, and
        # nothing without a category is ever fetched.
        crawler._ensure_other(session)
    return new


def _due_shows(crawler: Crawler, wanted: Wanted, now: datetime) -> list[str]:
    """New, still running, with upcoming episodes, or due by the spread.

    IGNORED SHOWS ARE NOT IN IT (spec "Ignored shows are not fetched"), and
    switched-off categories are not either — a category the operator took out
    of the download list must not come back in through the nightly door.
    """
    recent = (now - timedelta(days=RUNNING_DAYS)).date()
    allowed = set(wanted.crawl_order)
    with crawler._scope() as session:
        upcoming = select(Programme.show_id).where(Programme.state == "upcoming").distinct()
        running = (
            select(Programme.show_id)
            .where(Programme.aired_on.isnot(None), Programme.aired_on >= recent)
            .distinct()
        )
        spread = Show.next_check_at.isnot(None) & (Show.next_check_at <= now)
        if not wanted.recheck_month:
            # The monthly recheck is a switch (design K13). With it off, a
            # Norway-only show is not pulled in by the spread — which is the
            # only thing that would ever have looked at it again.
            spread = spread & (Show.state != "geo")
        conditions = [
            Show.last_checked_at.is_(None),
            Show.id.in_(upcoming),
            Show.id.in_(running),
            spread,
        ]
        # The category filter is in the QUERY, not a loop over the answer: at
        # 12,000 shows a `session.get` per row is 12,000 round trips before a
        # check has made its first request to NRK.
        chosen = list(
            session.scalars(
                select(Show.id)
                .where(
                    Show.ignored.is_(False),
                    or_(Show.category_id.is_(None), Show.category_id.in_(allowed)),
                    or_(*conditions),
                )
                .order_by(Show.next_check_at.is_(None).desc(), Show.next_check_at, Show.id)
            )
        )
    return chosen


def _check_show(crawler: Crawler, run_id: int, show_id: str, now: datetime) -> None:
    """Re-read one show's catalogue entry and, for a series whose episodes do
    not come with it, its newest season.

    THE NEWEST SEASON AND NOT ALL OF THEM, on purpose: Dagsrevyen has 602,
    and only the newest can gain an episode. A season that changed further
    back is caught by the monthly spread, which marks every season unread
    again, and by the programme-level states the series answer itself
    carries.
    """
    with crawler._scope() as session:
        show = session.get(Show, show_id)
        if show is None:
            return
        deep = show.next_check_at is not None and as_utc(show.next_check_at) <= now
        standalone = show.kind == "program"

    if standalone:
        # Its programmes carry their own catalogue entry; `do_programme`
        # fetches it, which is also what re-reads availability.
        with crawler._scope() as session:
            ids = list(
                session.scalars(select(Programme.id).where(Programme.show_id == show_id))
            )
        for programme_id in ids:
            if crawler.paused():
                break
            crawler.do_programme(run_id, programme_id, force=True)
        _mark_checked(crawler, show_id, now)
        return

    label = crawler._read_series(run_id, show_id, _title_of(crawler, show_id))
    if "failed" in label:
        _mark_checked(crawler, show_id, now)
        return

    with crawler._scope() as session:
        seasons = list(
            session.scalars(
                select(Season).where(Season.show_id == show_id).order_by(Season.sort_index)
            )
        )
        if seasons:
            if deep:
                for season in seasons:
                    season.fetched = False
            else:
                seasons[-1].fetched = False
        crawler._recount_seasons(session, show_id)

    # The seasons just marked unread are read now, so the check's history is
    # complete rather than finishing silently during the crawl that follows.
    # `was` is the no-progress guard: a season that cannot be read must cost
    # one attempt, not an endless night (see `_fetch_pending`).
    was = None
    while not crawler.paused():
        crawler.beat("trying failed programmes again")
        with crawler._scope() as session:
            pending = session.scalar(
                select(func.count())
                .select_from(Season)
                .where(Season.show_id == show_id, Season.fetched.is_(False))
            )
        if not pending or pending == was:
            break
        was = pending
        crawler._do_show(run_id, show_id)
    _mark_checked(crawler, show_id, now)


def _title_of(crawler: Crawler, show_id: str) -> str:
    with crawler._scope() as session:
        show = session.get(Show, show_id)
        return show.title if show is not None else show_id


def _mark_checked(crawler: Crawler, show_id: str, now: datetime) -> None:
    with crawler._scope() as session:
        show = session.get(Show, show_id)
        if show is None:
            return
        show.last_checked_at = now
        show.next_check_at = now + timedelta(days=SPREAD_DAYS)


def _fetch_pending(crawler: Crawler, run_id: int, wanted: Wanted) -> int:
    """Everything the catalogue re-read left `waiting`: new episodes, and the
    ones that stopped being Norway-only or upcoming.

    THE QUEUE IS A QUERY, so the loop stops when the same programme comes
    back twice: a programme that cannot be moved out of `waiting` — because
    it vanished, or because of a defect — must cost one attempt and not an
    endless night.
    """
    done = 0
    last = None
    while done < MAX_PROGRAMMES_PER_CHECK and not crawler.paused():
        crawler.beat("fetching new programmes")
        with crawler._scope() as session:
            programme_id = session.scalar(
                select(Programme.id)
                .join(Show, Show.id == Programme.show_id)
                .where(
                    Programme.state == "waiting",
                    Programme.ignored.is_(False),
                    Show.ignored.is_(False),
                    Show.category_id.in_(wanted.crawl_order),
                    Show.last_checked_at.isnot(None),
                    Show.seasons_pending == 0,
                )
                .order_by(Programme.show_id, Programme.id)
                .limit(1)
            )
        if programme_id is None or programme_id == last:
            return done
        last = programme_id
        crawler.do_programme(run_id, programme_id)
        done += 1
    return done


# --------------------------------------------------------------------------
# The week-later refetch (design K13)
# --------------------------------------------------------------------------


def _due_refetch(crawler: Crawler, now: datetime) -> str | None:
    with crawler._scope() as session:
        return session.scalar(
            select(Programme.id)
            .join(Show, Show.id == Programme.show_id)
            .where(
                Programme.refetch_after.isnot(None),
                Programme.refetch_after <= now,
                Programme.ignored.is_(False),
                Show.ignored.is_(False),
            )
            .order_by(Programme.refetch_after)
            .limit(1)
        )


def _refetch_due(crawler: Crawler, run_id: int, wanted: Wanted, now: datetime, limit: int) -> int:
    if not wanted.reread_week:
        return 0
    done = 0
    last = None
    while done < limit and not crawler.paused():
        crawler.beat("fetching subtitles again")
        programme_id = _due_refetch(crawler, now)
        if programme_id is None or programme_id == last:
            break  # see `_fetch_pending`: no progress is a reason to stop
        last = programme_id
        crawler.do_programme(run_id, programme_id, force=True)
        done += 1
    return done


def next_refetch(crawler: Crawler, wanted: Wanted) -> str | None:
    """One due refetch, as one unit of the main loop.

    Done a programme at a time rather than in a batch so that a backlog of
    refetches never blocks the crawl for an hour: the loop re-reads the
    wanted state between every one of them.
    """
    if not wanted.reread_week:
        return None
    programme_id = _due_refetch(crawler, wanted.now)
    if programme_id is None:
        return None
    with crawler._scope() as session:
        run_id = open_run(
            session, "manual", note="Subtitles fetched again after a week",
            now=wanted.now,
        ).id
    result = crawler.do_programme(run_id, programme_id, force=True)
    with crawler._scope() as session:
        close_run(session, run_id, now=wanted.now)
    return f"refetch {result}"


# --------------------------------------------------------------------------
# "Check again" on one episode (acceptance 24)
# --------------------------------------------------------------------------


def recheck(crawler: Crawler, programme_id: str) -> str:
    """One ordinary request, through the one limiter (spec "Geo blocks are
    respected": "one ordinary request is made and the answer reads 'Still
    Norway only'").

    `recheck_result` is written ONLY when the answer changed. When it did
    not, the column stays NULL and `api/catalogue_api.py` prints its own
    "Still Norway only" off the state — one sentence, in one place, instead
    of two that can drift.
    """
    with crawler._scope() as session:
        programme = session.get(Programme, programme_id)
        if programme is None:
            return f"recheck {programme_id}: gone"
        before = programme.state
        before_lines = programme.line_count
        run_id = open_run(
            session, "recheck", note=programme.title or programme_id, now=crawler._now()
        ).id

    crawler.do_programme(run_id, programme_id, force=True)

    with crawler._scope() as session:
        programme = session.get(Programme, programme_id)
        run = session.get(Run, run_id)
        after = programme.state if programme is not None else before
        if programme is not None:
            # Cleared by `_finish`/`_fail` already; set here as well so a
            # programme that vanished mid-check cannot leave the page spinning
            # on "Checking" for ever.
            programme.recheck_requested_at = None
            if after != before:
                programme.recheck_result = _changed_label(after, programme.line_count)
            elif after == "subtitled" and programme.line_count != before_lines:
                programme.recheck_result = f"Subtitles changed, {programme.line_count} lines"
            else:
                programme.recheck_result = None
        if run is not None:
            run.detail = {"programme": programme_id, "from": before, "to": after}
        close_run(session, run_id, now=crawler._now())
    return f"recheck {programme_id}: {before} -> {after}"


def _changed_label(state: str, lines: int) -> str:
    return {
        "subtitled": f"Subtitles found, {lines} lines",
        "geo": "Now Norway only",
        "expired": "Now expired",
        "none": "No subtitles now",
        "upcoming": "Not yet",
        "failed": "Could not be read",
    }.get(state, "Checked")


# --------------------------------------------------------------------------
# "Try failed again" (spec "Failures are visible and can be retried")
# --------------------------------------------------------------------------


def retry_failures(crawler: Crawler, run_id: int) -> str:
    """Repair the run the operator pointed at.

    THE MEASURE OF SUCCESS IS THAT ROW. "The row no longer shows '2 failed'"
    — so a programme that succeeds this time has its failure REMOVED from the
    original run, its line count added to that run's total, and the run's
    failure count decremented. Recording the repair only in a new run would
    leave the operator looking at the same "2 failed" they just fixed.
    """
    with crawler._scope() as session:
        settings_mod.get_settings(session).retry_requested_run = None
        run = session.get(Run, run_id)
        if run is None:
            return f"retry: no run {run_id}"
        ids = list(
            session.scalars(
                select(Programme.id).where(
                    Programme.last_run_id == run_id, Programme.state == "failed"
                )
            )
        )
        retry_run_id = open_run(
            session, "manual", note=f"Try failed again ({len(ids)} programmes)",
            detail={"retried_run": run_id}, now=crawler._now(),
        ).id

    fixed = 0
    for programme_id in ids:
        if crawler.paused():
            break
        crawler.do_programme(retry_run_id, programme_id, force=True)
        with crawler._scope() as session:
            programme = session.get(Programme, programme_id)
            if programme is None or programme.state == "failed":
                continue
            fixed += 1
            original = session.get(Run, run_id)
            if original is not None:
                original.failures = max(0, original.failures - 1)
                original.lines_added += programme.line_count
            session.execute(
                delete(RunItem).where(
                    RunItem.run_id == run_id,
                    RunItem.programme_id == programme_id,
                    RunItem.kind == "fail",
                )
            )
            # The programme now belongs to the run that finished it.
            programme.last_run_id = retry_run_id

    with crawler._scope() as session:
        run = session.get(Run, retry_run_id)
        if run is not None:
            run.detail = {"retried_run": run_id, "fixed": fixed, "tried": len(ids)}
        close_run(session, retry_run_id, now=crawler._now())
    return f"retry run {run_id}: {fixed} of {len(ids)} fixed"


# --------------------------------------------------------------------------
# The trial (spec "A small trial can run before the full crawl")
# --------------------------------------------------------------------------


#: Series a trial reads per category before it takes programmes. Five is
#: enough variety for twenty programmes and about a hundred requests in all.
TRIAL_SHOWS = 5


def trial(crawler: Crawler, n: int) -> str:
    """One unit of the N-programme trial, spread over all categories.

    ONE UNIT PER CALL, not the whole trial, so the loop keeps re-reading the
    wanted state and SIGTERM still lands between programmes. The trial's
    progress IS its `Run` row (`programmes_done`), so a kill continues it
    rather than starting 200 programmes again.

    IT SHARES THE CATALOGUE PASSES WITH THE FULL CRAWL. Passes 1 and 2 are
    recorded against the full crawl's own run, so a trial that read the
    letters does not make the crawl that follows read them a second time —
    and "the full crawl later skips those programmes" is then simply "their
    state is no longer waiting".
    """
    with crawler._scope() as session:
        wanted = _wanted(session, crawler)
        run = session.scalar(
            select(Run)
            .where(Run.kind == "trial", Run.status == "running")
            .order_by(Run.started_at.desc())
            .limit(1)
        )
        if run is None:
            run = open_run(
                session, "trial", detail={"programmes": n, "sub": 0, "none": 0, "geo": 0},
                now=crawler._now(),
            )
        run_id, done = run.id, run.programmes_done

    if done >= n:
        return _close_trial(crawler, run_id, n)

    # The catalogue first, under the FULL crawl's progress record.
    with crawler._scope() as session:
        full_id, detail = crawler._full_run(session)
        letter = crawler._next_letter(detail)
        need_categories = "cats" not in detail
        category = None
        if letter is None and not need_categories:
            category = crawler._next_listing(session, detail)
        if full_id is None and (letter is not None or need_categories
                                or category is not None):
            full_id, detail = crawler._full_run(session, create=True)
    if letter is not None:
        return "trial: " + crawler._do_letter(full_id, letter)
    if need_categories:
        return "trial: " + crawler._do_category_list(full_id)
    if category is not None:
        return "trial: " + crawler._do_full_listing(full_id, category)

    unit = _next_trial_unit(crawler, wanted, run_id, done)
    if unit is None:
        return _close_trial(crawler, run_id, n)
    kind, ident = unit
    if kind == "show":
        _count_trial_show(crawler, run_id, ident)
        return "trial: " + crawler._do_show(run_id, ident)

    before = _state_of(crawler, ident)
    result = crawler.do_programme(run_id, ident)
    after = _state_of(crawler, ident)
    if after != before or after != "waiting":
        _tally(crawler, run_id, after)
    return "trial: " + result


def _next_trial_unit(crawler: Crawler, wanted: Wanted, run_id: int,
                     done: int) -> tuple[str, str] | None:
    """What the trial fetches next: a sample, not the catalogue.

    NOT `Crawler._next_unit`. That one reads EVERY show of a category before
    its first programme, which is right for a crawl that wants an honest
    total and wrong here: against NRK's ~12,000 titles, a 200-programme trial
    spent hours on show pages before it fetched one subtitle.

    Round-robin over the categories, so 200 programmes are 20 from each of
    ten rather than 200 from Drama. In each: read up to `TRIAL_SHOWS` series,
    one season apiece, then take programmes from whichever show has given the
    fewest. Only when no category has anything waiting does it read further.

    THE SHOWS READ ARE COUNTED ON THE RUN, not in the `shows` table: with no
    category endpoint every title starts under "Other" and leaves it the
    moment it is read, so a count of read shows there would stay at zero and
    the limit would never bite. "Other" gets a larger share for the same
    reason: it is then the only way to reach any other category.
    """
    order = list(wanted.crawl_order)
    if order:
        order = order[done % len(order):] + order[: done % len(order)]
    with crawler._scope() as session:
        run = session.get(Run, run_id)
        counted = dict((run.detail or {}).get("shows") or {}) if run is not None else {}
        for category_id in order:
            limit = TRIAL_SHOWS * (10 if category_id == OTHER_CATEGORY_ID else 1)
            here = (Show.category_id == category_id, Show.ignored.is_(False))
            has_programmes = select(Programme.id).where(Programme.show_id == Show.id).exists()

            # Read, but its episodes are listed per season: read one season.
            show_id = session.scalar(
                select(Show.id)
                .where(*here, Show.last_checked_at.isnot(None),
                       Show.seasons_pending > 0, ~has_programmes)
                .order_by(Show.id).limit(1)
            )
            if show_id is not None:
                return ("show", show_id)

            unread = session.scalar(
                select(Show.id).where(*here, Show.last_checked_at.is_(None))
                .order_by(Show.id).limit(1)
            )
            if unread is not None and int(counted.get(category_id, 0)) < limit:
                return ("show", unread)

            taken = (
                select(Programme.show_id, func.count().label("n"))
                .where(Programme.last_run_id == run_id)
                .group_by(Programme.show_id)
                .subquery()
            )
            programme_id = session.scalar(
                select(Programme.id)
                .join(Show, Show.id == Programme.show_id)
                .outerjoin(taken, taken.c.show_id == Show.id)
                .where(*here, Programme.ignored.is_(False), Programme.state == "waiting")
                # Series before standalone titles on a tie: they are the few
                # this trial paid a request to read.
                .order_by(func.coalesce(taken.c.n, 0), Show.kind.desc(), Show.id, Programme.id)
                .limit(1)
            )
            if programme_id is not None:
                return ("programme", programme_id)
        # The sample ran dry: go on as the full crawl would.
    return crawler._next_unit(wanted, rotate=done)


def _count_trial_show(crawler: Crawler, run_id: int, show_id: str) -> None:
    with crawler._scope() as session:
        run, show = session.get(Run, run_id), session.get(Show, show_id)
        if run is None or show is None or show.last_checked_at is not None:
            return
        detail = dict(run.detail or {})
        counted = dict(detail.get("shows") or {})
        counted[show.category_id] = int(counted.get(show.category_id, 0)) + 1
        detail["shows"] = counted
        run.detail = detail


def end_stopped_trial(crawler: Crawler, session) -> None:
    """Close the row of a trial the operator has withdrawn."""
    for run in session.scalars(
        select(Run).where(Run.kind == "trial", Run.status == "running")
    ):
        _report_trial(session, run, f"Stopped after {run.programmes_done}")
        close_run(session, run.id, status="stopped", now=crawler._now())


def _wanted(session, crawler: Crawler) -> Wanted:
    from crawl.runner import read_wanted

    return read_wanted(session, crawler._now())


def _state_of(crawler: Crawler, programme_id: str) -> str:
    with crawler._scope() as session:
        programme = session.get(Programme, programme_id)
        return programme.state if programme is not None else "waiting"


def _tally(crawler: Crawler, run_id: int, state: str) -> None:
    """The three counts design K9's trial exists to produce."""
    key = {"subtitled": "sub", "none": "none", "geo": "geo"}.get(state)
    if key is None:
        return
    with crawler._scope() as session:
        run = session.get(Run, run_id)
        if run is None:
            return
        detail = dict(run.detail or {})
        detail[key] = int(detail.get(key, 0)) + 1
        run.detail = detail


def _report_trial(session, run: Run, label: str) -> None:
    detail = dict(run.detail or {})
    counts = (
        f"{detail.get('sub', 0)} subtitled, {detail.get('none', 0)} no subtitles, "
        f"{detail.get('geo', 0)} Norway only"
    )
    run.note = counts
    # Written directly, first in the list: `RunLog` caps a run's lines, and by
    # now it is full, so the trial's whole result became part of "33 more".
    session.add(RunItem(run_id=run.id, label=label, value=counts, kind="ok", position=-1))


def _close_trial(crawler: Crawler, run_id: int, n: int) -> str:
    with crawler._scope() as session:
        settings_mod.get_settings(session).trial_requested = None
        run = session.get(Run, run_id)
        if run is not None:
            _report_trial(session, run, "Trial result")
        close_run(session, run_id, now=crawler._now())
    return f"trial of {n} finished"
