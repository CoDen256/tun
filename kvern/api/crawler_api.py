"""
api/crawler_api.py — the crawler page (spec kvern-crawler, kvern-ui).

THIS MODULE MAKES NO REQUEST TO NRK AND STARTS NOTHING. It reads the
crawler's progress out of the database and writes the operator's WISHES back
into the settings row; `kvern-crawler` reads those before its next request
(design K1). That is the whole reason restarting the UI cannot interrupt a
two-day crawl, and the reason Pause takes effect "from the next programme"
rather than by killing anything.

HONEST NUMBERS (spec "Progress and finish time are shown honestly"). While
any show's episode list is unread, the total is an ESTIMATE and both it and
the time left are marked `approx`, which is what puts "about" in front of
them on the page. Nothing here rounds an estimate into a fact.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import func, or_, select

import settings as settings_mod
from db.models import Category, Programme, Run, RunItem, Setting, Show
from db.session import get_sessionmaker
from nrk import shapes

bp = Blueprint("crawler_api", __name__)

#: A crawler that has not written its heartbeat for this long is reported as
#: not running — the mill stands still and the status line says so (design,
#: "States the mockup does not show"). Three times its own 10 s beat, so a
#: slow request never reads as a dead process.
#:
#: ONE DEFINITION. `scripts/rebuild_index.py` asks the same question for a
#: different reason (it must not swap the index out from under a live
#: writer), and the two answers must be the same answer.
HEARTBEAT_GRACE = timedelta(seconds=30)

#: Requests per programme: the playback manifest, then the subtitle file.
#: The same two the mockup's finish time assumed.
REQUESTS_PER_PROGRAMME = 2

#: How many runs the history shows. The mockup shows five; more than this is
#: a log, not a history.
RUNS_SHOWN = 12

#: The five colours of the legend. `expired` has no colour of its own in the
#: approved screen, so it counts as whatever it IS — a programme whose
#: subtitles kvern holds is subtitled, one whose it never got is not.
LEGEND = ("s", "n", "g", "f", "w")


#: The map and the legend must colour a programme the same way, so there is
#: one function and `crawl/field.py` owns it — it is the half that has to
#: decide a square and can never be revisited.
from crawl.field import legend_key as _legend_key  # noqa: E402


@bp.get("/api/crawler")
def crawler():
    now = datetime.now(timezone.utc)
    with get_sessionmaker()() as session:
        s = settings_mod.get_settings(session)
        cats = settings_mod.categories(session, "crawl")

        # IGNORED PROGRAMMES ARE NOT THE CRAWL'S WORK. "The system SHALL NOT
        # fetch new subtitles for an ignored show or episode" (spec
        # kvern-crawler), so a new episode of an ignored show sits `waiting`
        # for as long as the ignoring lasts — correctly. Counting it here
        # made the page promise a finish that never came: "8 waiting, about
        # 4 seconds left", for ever, with the percentage stuck below 100.
        # They come back into the count the moment the ignoring ends, which
        # is also when the crawl will fetch them.
        rows = session.execute(
            select(
                Show.category_id,
                Programme.state,
                func.count().filter(Programme.line_count > 0),
                func.count(),
            )
            .join(Show, Show.id == Programme.show_id)
            .where(Programme.ignored.is_(False), Show.ignored.is_(False))
            .group_by(Show.category_id, Programme.state)
        ).all()

        per_cat: dict = {}
        counts = {k: 0 for k in LEGEND}
        for category_id, state, with_lines, total in rows:
            bucket = per_cat.setdefault(category_id, {k: 0 for k in LEGEND})
            # A state can straddle the legend only for `expired`; split it so
            # both halves land where they belong.
            if state == "expired":
                bucket["s"] += int(with_lines)
                bucket["n"] += int(total) - int(with_lines)
                counts["s"] += int(with_lines)
                counts["n"] += int(total) - int(with_lines)
                continue
            key = _legend_key(state, bool(with_lines))
            bucket[key] += int(total)
            counts[key] += int(total)

        done = sum(sum(v for k, v in b.items() if k != "w") for b in per_cat.values())
        waiting = counts["w"]
        known = done + waiting
        total, approx = _estimate(session, known)

        field = []
        for cat in cats:
            bucket = per_cat.get(cat.id, {k: 0 for k in LEGEND})
            cat_done = sum(v for k, v in bucket.items() if k != "w")
            cat_total = cat_done + bucket["w"]
            field.append(
                {
                    "c": cat.id,
                    "t": cat.name,
                    "on": cat.crawl_on,
                    "done": cat_done,
                    "total": cat_total,
                    "cells": cat.cells,
                    "pct": int(cat_done / cat_total * 100) if cat_total else 0,
                }
            )

        alive = bool(s.crawler_heartbeat_at and (now - s.crawler_heartbeat_at) < HEARTBEAT_GRACE)
        running = bool(s.crawl_started and s.crawl_running)
        # Waiting programmes in categories that are switched OFF for download
        # are not work the crawl is going to do, so they are not in the time
        # left either (spec "Switched off for the crawl only").
        off = {c.id for c in cats if not c.crawl_on}
        pending = sum(b["w"] for cid, b in per_cat.items() if cid not in off)
        # A TRIAL RUNS WHETHER OR NOT THE CRAWL DOES, so it is reported on its
        # own. Judging it by `crawl_running` made the page say "Everything is
        # in" over a crawler that was busy talking to NRK.
        trial = _trial(session, s)
        eta = int(pending * REQUESTS_PER_PROGRAMME / max(s.rps, 0.1)) if pending else None

        # FINISHED IS NOT "NOTHING IS WAITING". Before the title lists are read
        # nothing waits either, and the page then said "Everything is in" and
        # hid the button over an empty kvern.
        finished = (
            bool(s.crawl_started) and not pending
            and not _unread_shows(session, off) and _catalogue_read(session)
        )

        body = {
            "started": s.crawl_started,
            "running": running,
            "alive": alive,
            "now": s.now_label if (running or trial) and alive else None,
            "done": done,
            "total": max(total, done),
            "approx": approx,
            # 100 when the work is done, not `null`. `null` means "no crawl
            # to show a percentage for", which is true before the first one
            # and was also being said after the last — so the navigation's
            # badge vanished at the moment it should have read 100%.
            "percent": (int(done / total * 100) if total else None) if s.crawl_started else None,
            # Running means "there is something to do and we are doing it".
            # With nothing left, `running: true` made the page offer Pause
            # for a crawl that had finished.
            "working": bool(trial) or (running and not finished),
            "finished": finished,
            "trial": trial,
            "rps": s.rps,
            "eta_seconds": eta,
            "throttled_until": _iso(s.throttled_until) if _future(s.throttled_until, now) else None,
            "counts": counts,
            "field": field,
            "runs": _runs(session, s),
            "next": _next_check(s, now),
        }
    return jsonify(body)


def _estimate(session, known: int):
    """Titles times the average number of programmes per title read so far
    (design K5). Returns `(total, approx)`; `approx` is what the page prints
    "about" for."""
    read_shows = session.scalar(
        select(func.count()).select_from(Show).where(Show.last_checked_at.isnot(None), Show.seasons_pending == 0)
    ) or 0
    all_shows = session.scalar(select(func.count()).select_from(Show)) or 0
    unread = max(0, all_shows - read_shows)
    if unread == 0:
        return known, False
    average = (known / read_shows) if read_shows else 8.0
    return int(known + unread * average), True


def _unread_shows(session, off: set) -> bool:
    """Is there a show the crawl would still open?"""
    where = [Show.ignored.is_(False), Show.category_id.isnot(None),
             or_(Show.last_checked_at.is_(None), Show.seasons_pending > 0)]
    if off:
        where.append(Show.category_id.notin_(off))
    return session.scalar(select(Show.id).where(*where).limit(1)) is not None


def _catalogue_read(session) -> bool:
    """Passes 1 and 2, from where the crawler records them: the newest full
    run (`Crawler._full_run`)."""
    detail = session.scalar(
        select(Run.detail).where(Run.kind == "full").order_by(Run.started_at.desc()).limit(1)
    ) or {}
    listed = detail.get("cats") == "gone" or detail.get("all_titles")
    return bool(listed) and set(shapes.LETTER_KEYS) <= set(detail.get("letters") or ())


def _trial(session, s: Setting) -> dict | None:
    """`{done, n}` while a trial is asked for or running, else None."""
    if not s.trial_requested:
        return None
    done = session.scalar(
        select(Run.programmes_done)
        .where(Run.kind == "trial", Run.status == "running")
        .order_by(Run.started_at.desc())
        .limit(1)
    )
    return {"done": min(done or 0, s.trial_requested), "n": s.trial_requested}


def _runs(session, s: Setting):
    runs = list(session.scalars(select(Run).order_by(Run.started_at.desc()).limit(RUNS_SHOWN)))
    if not runs:
        return []
    items = {}
    for item in session.scalars(
        select(RunItem).where(RunItem.run_id.in_([r.id for r in runs])).order_by(RunItem.position)
    ):
        items.setdefault(item.run_id, []).append([item.label, item.value])
    out = []
    for run in runs:
        out.append(
            {
                "id": run.id,
                "d": _when(run.started_at),
                "k": _kind(run, s),
                "n": run.lines_added,
                "m": _duration(run, s),
                "bad": run.failures,
                "note": bool(run.note),
                "items": items.get(run.id, []),
            }
        )
    return out


def _kind(run: Run, s: Setting) -> str:
    if _only_titles(run, s):
        return "Titles, read for the full crawl"
    if run.kind == "trial":
        n = (run.detail or {}).get("programmes", "")
        return f"Trial, {n} programmes" if n else "Trial"
    return {
        "full": "Full crawl started",
        "nightly": "Nightly check",
        "manual": "Check for new",
        "recheck": "Check again",
        "throttle": "NRK asked to slow down",
    }.get(run.kind, run.kind)


def _only_titles(run: Run, s: Setting) -> bool:
    """A trial reads the title lists into the full crawl's own row, so the
    crawl need not read them again. Until that crawl has fetched a programme
    or is switched on, calling the row "Full crawl started, running" says
    something is happening that is not.

    Judged by what the row HOLDS, not by `crawl_started`: a trial asked for
    before 2026-12-23 set that flag too.
    """
    return (run.kind == "full" and run.finished_at is None
            and not run.programmes_done and not s.crawl_running)


def _duration(run: Run, s: Setting) -> str:
    if run.finished_at is None:
        if run.kind == "full" and not s.crawl_running and not s.trial_requested:
            return "ready" if _only_titles(run, s) else "paused"
        return "running"
    seconds = max(0, int((run.finished_at - run.started_at).total_seconds()))
    if seconds < 90:
        return f"{seconds} s"
    minutes = round(seconds / 60)
    return f"{minutes} min" if minutes < 120 else f"{round(minutes / 60)} h"


def _when(value: datetime) -> str:
    from .common import MONTHS

    today = datetime.now(timezone.utc).date()
    stamp = value.strftime("%H:%M")
    if value.date() == today:
        return f"Today, {stamp}"
    return f"{value.day} {MONTHS[value.month - 1]}, {stamp}"


def _next_check(s: Setting, now: datetime) -> str | None:
    return s.nightly_time if s.nightly else None


def _iso(value):
    return None if value is None else value.isoformat()


def _future(value, now) -> bool:
    return bool(value and value > now)


# --- the operator's wishes -------------------------------------------------


def _wish(apply):
    with get_sessionmaker()() as session:
        s = settings_mod.get_settings(session)
        body = apply(session, s) or {}
        session.commit()
    return jsonify({"ok": True, **body})


@bp.post("/api/crawler/start")
def start():
    def go(session, s):
        s.crawl_started = True
        s.crawl_running = True
    return _wish(go)


@bp.post("/api/crawler/pause")
def pause():
    def go(session, s):
        s.crawl_running = False
    return _wish(go)


@bp.post("/api/crawler/resume")
def resume():
    def go(session, s):
        s.crawl_started = True
        s.crawl_running = True
    return _wish(go)


@bp.post("/api/crawler/check")
def check_now():
    def go(session, s):
        s.check_requested_at = datetime.now(timezone.utc)
    return _wish(go)


@bp.post("/api/crawler/retry")
def retry():
    run_id = (request.get_json(silent=True) or {}).get("run")
    def go(session, s):
        s.retry_requested_run = int(run_id) if run_id else None
    if not run_id:
        return jsonify({"error": "which run?"}), 400
    return _wish(go)


@bp.post("/api/crawler/trial")
def trial():
    """The 200-programme trial of the migration plan. Asked for here; run by
    the crawler, through the same limiter as everything else."""
    n = (request.get_json(silent=True) or {}).get("n", 200)
    try:
        n = max(1, min(5000, int(n)))
    except (TypeError, ValueError):
        return jsonify({"error": "n must be a number"}), 400

    def go(session, s):
        # NOT `crawl_started`: the full crawl is a separate decision, and its
        # button must still read "Start" once the trial is over.
        s.trial_requested = n
    return _wish(go)


@bp.post("/api/crawler/trial/stop")
def stop_trial():
    """Withdraw the trial. The crawler finishes the unit it is on, closes the
    history row with the counts so far, and keeps everything it fetched."""
    def go(session, s):
        s.trial_requested = None
    return _wish(go)
