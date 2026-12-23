"""
api/settings_api.py — the settings page (spec kvern-ui "Settings").

STORED AT ONCE, WITHOUT A SAVE BUTTON. Every route here writes one field and
returns, so the page never holds unsaved state — which is what makes "every
setting survives a reload and is the same in a second browser" true rather
than hoped for.

TWO CATEGORY LISTS, NEVER ONE. `list` is always named explicitly and each
list writes only its own two columns, so "neither list affects the other"
cannot be broken by a careless loop.
"""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, Response, jsonify, request
from sqlalchemy import func, select

import settings as settings_mod
from archive.bundle import Bundle
from db.models import Category, Ignore, Programme, Show
from db.session import get_sessionmaker

bp = Blueprint("settings_api", __name__)

#: Only these, and only with these values. A setting the page cannot produce
#: is a 400: a stored `sort: "relevance"` would render as no selected button
#: at all, which looks like the page is broken rather than the request.
SCALARS = {
    "group": ("group_by_show", lambda v: bool(v)),
    "sort": ("default_sort", lambda v: v if v in settings_mod.SORTS else None),
    "lead": ("lead_seconds", lambda v: int(v) if int(v) in settings_mod.LEADS else None),
    "night": ("nightly", lambda v: bool(v)),
    "time": ("nightly_time", lambda v: v if _is_time(v) else None),
    "rps": ("rps", lambda v: float(v) if float(v) in settings_mod.SPEEDS else None),
    "reread": ("reread_week", lambda v: bool(v)),
    "recheck": ("recheck_month", lambda v: bool(v)),
}


def _is_time(value) -> bool:
    try:
        hour, minute = str(value).split(":")
        return 0 <= int(hour) < 24 and 0 <= int(minute) < 60 and len(minute) == 2
    except (ValueError, AttributeError):
        return False


def payload(session) -> dict:
    s = settings_mod.get_settings(session)
    ignores = list(session.scalars(select(Ignore)))
    show_ids = [i.nrk_id for i in ignores if i.scope == "show"]
    ep_ids = [i.nrk_id for i in ignores if i.scope == "episode"]
    shows = {
        r.id: r for r in session.scalars(select(Show).where(Show.id.in_(show_ids + [])))
    } if show_ids else {}
    eps = {
        r.id: r for r in session.scalars(select(Programme).where(Programme.id.in_(ep_ids)))
    } if ep_ids else {}
    ep_shows = {
        r.id: r for r in session.scalars(select(Show).where(Show.id.in_({p.show_id for p in eps.values()})))
    } if eps else {}

    listed = []
    for ignore in ignores:
        if ignore.scope == "show":
            row = shows.get(ignore.nrk_id)
            listed.append({"w": "s", "id": ignore.nrk_id,
                           "t": row.title if row else ignore.nrk_id, "k": "Whole show"})
        else:
            p = eps.get(ignore.nrk_id)
            show = ep_shows.get(p.show_id) if p else None
            title = ignore.nrk_id
            if p is not None:
                label = p.title or (f"S{p.season_number} E{p.episode_number}")
                title = f"{show.title} {label}" if show else label
            listed.append({"w": "e", "id": ignore.nrk_id, "t": title, "k": "Episode"})

    return {
        "group": s.group_by_show,
        "sort": s.default_sort,
        "lead": s.lead_seconds,
        "night": s.nightly,
        "time": s.nightly_time,
        "rps": s.rps,
        "reread": s.reread_week,
        "recheck": s.recheck_month,
        # `c` is NRK's id (what every other route keys on) and `t` is what a
        # person reads. The two differ for real data — `drama` / `Drama` —
        # and only `t` ever reaches the page.
        "cats": {
            which: [
                {"c": c.id, "t": c.name, "on": c.search_on if which == "search" else c.crawl_on}
                for c in settings_mod.categories(session, which)
            ]
            for which in ("search", "crawl")
        },
        "ignored": listed,
        "archive": {
            "bytes": s.archive_bytes,
            "files": s.archive_files,
            "at": s.archive_at.isoformat() if s.archive_at else None,
            "state": s.archive_state,
        },
    }


@bp.get("/api/settings")
def get_settings():
    with get_sessionmaker()() as session:
        return jsonify(payload(session))


@bp.get("/api/boot")
def boot():
    """Everything the page needs before it can draw anything, in ONE request.

    Three round trips on a cold load (settings, the year span, whether there
    is an index at all) would each be a moment where the page is drawn with a
    default that is about to change under it — the year chart in particular,
    whose bars are laid out from the span.
    """
    from flask import current_app

    engine = current_app.extensions["kvern"]["engine"]
    with get_sessionmaker()() as session:
        first, last = session.execute(
            select(func.min(Programme.year), func.max(Programme.year)).where(Programme.line_count > 0)
        ).one()
        this_year = datetime.now(timezone.utc).year
        # "From the earliest year that has subtitles to this year"
        # (design.md). Before the first crawl there is no earliest year, so
        # the chart spans the last thirty — a sensible empty chart rather
        # than a single bar.
        span = [int(first) if first else this_year - 29, max(this_year, int(last or 0))]
        return jsonify(
            {
                "settings": payload(session),
                "span": span,
                "index_ready": engine.store.ready(),
                "lines": engine.store.num_docs(),
            }
        )


@bp.patch("/api/settings")
def patch_settings():
    data = request.get_json(silent=True) or {}
    unknown = [k for k in data if k not in SCALARS]
    if unknown:
        return jsonify({"error": "unknown setting", "detail": ", ".join(sorted(unknown))}), 400
    with get_sessionmaker()() as session:
        s = settings_mod.get_settings(session)
        for key, raw in data.items():
            column, clean = SCALARS[key]
            try:
                value = clean(raw)
            except (TypeError, ValueError):
                value = None
            if value is None:
                return jsonify({"error": "bad value", "detail": f"{key}={raw!r}"}), 400
            setattr(s, column, value)
            # Choosing Shuffle again must really shuffle again (spec "Other
            # sort orders"), and the only place that choice is recorded is
            # here.
            if key == "sort" and value == "shuffle":
                s.shuffle_seed += 1
        session.commit()
        return jsonify(payload(session))


@bp.post("/api/settings/reshuffle")
def reshuffle():
    """Choosing Shuffle from the sort popover, which does not go through
    `/api/settings` because it is not a stored default."""
    with get_sessionmaker()() as session:
        s = settings_mod.get_settings(session)
        s.shuffle_seed += 1
        session.commit()
        return jsonify({"seed": s.shuffle_seed})


@bp.put("/api/settings/categories")
def reorder_categories():
    data = request.get_json(silent=True) or {}
    which = data.get("list")
    order = data.get("order") or []
    if which not in ("search", "crawl") or not isinstance(order, list):
        return jsonify({"error": "list must be search or crawl, with an order"}), 400
    with get_sessionmaker()() as session:
        known = {c.id: c for c in session.scalars(select(Category))}
        missing = [c for c in order if c not in known]
        if missing:
            return jsonify({"error": "no such category", "detail": ", ".join(missing)}), 400
        for position, cid in enumerate(order):
            setattr(known[cid], "search_pos" if which == "search" else "crawl_pos", position)
        # Anything the page did not mention keeps a position past the list,
        # so a category NRK added between the page loading and this call is
        # not silently moved to the front.
        for cid, row in known.items():
            if cid not in order:
                setattr(row, "search_pos" if which == "search" else "crawl_pos", len(order) + 1)
        session.commit()
        return jsonify(payload(session))


@bp.put("/api/settings/categories/<category_id>")
def switch_category(category_id):
    data = request.get_json(silent=True) or {}
    which = data.get("list")
    if which not in ("search", "crawl") or "on" not in data:
        return jsonify({"error": "list must be search or crawl, with on"}), 400
    with get_sessionmaker()() as session:
        row = session.get(Category, category_id)
        if row is None:
            return jsonify({"error": "no such category"}), 404
        setattr(row, "search_on" if which == "search" else "crawl_on", bool(data["on"]))
        session.commit()
        return jsonify(payload(session))


@bp.post("/api/backup")
def backup_now():
    """Asks; the crawler writes. Archiving walks the whole `originals`
    directory, which is the one process allowed to touch that volume."""
    with get_sessionmaker()() as session:
        s = settings_mod.get_settings(session)
        s.backup_requested_at = datetime.now(timezone.utc)
        s.archive_state = "working"
        session.commit()
        return jsonify({"state": "working"}), 202


@bp.get("/api/backup/download")
def download_backup():
    """Every yearly archive in one file, for the operator to keep elsewhere.

    READS ONLY, so it needs neither the crawler nor the database: the copy
    can still be taken when either of them is the thing that broke.
    """
    bundle = Bundle()
    if not len(bundle):
        return jsonify({"error": "nothing is archived yet"}), 404
    response = Response(bundle, mimetype="application/x-tar")
    response.content_length = bundle.size
    response.headers["Content-Disposition"] = f'attachment; filename="{bundle.filename}"'
    response.headers["Cache-Control"] = "no-store"
    # Also when the browser gives up, or asked with HEAD and nothing was sent.
    response.call_on_close(bundle.close)
    return response
