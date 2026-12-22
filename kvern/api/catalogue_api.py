"""
api/catalogue_api.py — the library, the show page, the transcript, the
ignores (spec kvern-catalogue, kvern-ui "Library" / "Show page").

THE COUNTS ARE THE LIST. "Each state shows a count equal to the number of
shows it lists" is only true if both come from the same query, so they do:
one pass over the filtered shows produces the seven counts and the rows.

THE TRANSCRIPT IS READ OFF THE FILE, not the index. The stored original is
what NRK served (design K2), so an episode's lines can be read even when it
expired, even when its show is ignored, and even when the index is being
rebuilt — all three of which the show page has to survive.
"""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func, select

import settings as settings_mod
from db.models import Category, Ignore, Programme, Season, Show
from db.session import get_sessionmaker
from subs import store as subs_store

from .common import category_names, episode_ref, show_ref

bp = Blueprint("catalogue_api", __name__)

#: The library's segmented control, in the mockup's order. "All" excludes
#: ignored shows (spec "Library").
STATES = ("sub", "none", "geo", "exp", "soon", "ign")


@bp.get("/api/shows")
def shows():
    needle = (request.args.get("q") or "").strip().lower()
    category = request.args.get("cat") or ""
    want = request.args.get("state") or "all"

    with get_sessionmaker()() as session:
        ignored = {i.nrk_id for i in session.scalars(select(Ignore)) if i.scope == "show"}
        stmt = select(Show)
        if needle:
            stmt = stmt.where(func.lower(Show.title).contains(needle))
        if category:
            stmt = stmt.where(Show.category_id == category)
        rows = list(session.scalars(stmt.order_by(Show.year_to.desc().nullslast(), Show.title)))

        counts = {k: 0 for k in ("all",) + STATES}
        listed = []
        for row in rows:
            state = "ign" if row.id in ignored else settings_mod.SHOW_STATE.get(row.state, "wait")
            if state != "ign":
                counts["all"] += 1
            if state in counts:
                counts[state] += 1
            if (want == "all" and state != "ign") or want == state:
                listed.append((row, state))

        subtitled = _subtitled_counts(session, [r.id for r, _ in listed])
        names = category_names(session)
        # The filter popover lists names, and `?cat=` carries the id.
        cats = [{"c": c.id, "t": names.get(c.id, c.id)}
                for c in settings_mod.categories(session, "search")]
        body = {
            "counts": counts,
            "cats": cats,
            "shows": [
                dict(show_ref(row, ignored=state == "ign", names=names),
                     subs=subtitled.get(row.id, (0, 0))[0],
                     eps=subtitled.get(row.id, (0, 0))[1])
                for row, state in listed
            ],
        }
    return jsonify(body)


def _subtitled_counts(session, show_ids):
    """"7 of 8" under a poster: episodes with lines, of all episodes. One
    grouped query rather than one per poster."""
    if not show_ids:
        return {}
    rows = session.execute(
        select(
            Programme.show_id,
            func.count().filter(Programme.line_count > 0),
            func.count(),
        )
        .where(Programme.show_id.in_(show_ids))
        .group_by(Programme.show_id)
    )
    return {sid: (int(subs), int(total)) for sid, subs, total in rows}


@bp.get("/api/show/<show_id>")
def show(show_id):
    with get_sessionmaker()() as session:
        row = session.get(Show, show_id)
        if row is None:
            return jsonify({"error": "no such show"}), 404
        ignores = {(i.scope, i.nrk_id) for i in session.scalars(select(Ignore))}
        programmes = list(
            session.scalars(
                select(Programme)
                .where(Programme.show_id == show_id)
                # Newest season first, episodes in order within it — the
                # mockup's `b.sn-a.sn || a.en-b.en`.
                .order_by(Programme.season_number.desc().nullslast(), Programme.episode_number)
            )
        )
        seasons = {
            s.id: s for s in session.scalars(select(Season).where(Season.show_id == show_id))
        }

        grouped: dict = {}
        for p in programmes:
            key = p.season_number if p.season_number is not None else 0
            grouped.setdefault(key, []).append(p)

        body = dict(
            show_ref(row, ignored=("show", show_id) in ignores, names=category_names(session)),
            d=row.description,
            y=[row.year_from, row.year_to],
            orig=row.original_title,
            lines=sum(p.line_count for p in programmes),
        )
        out_seasons = []
        for number, eps in sorted(grouped.items(), key=lambda kv: -kv[0]):
            out_seasons.append(
                {
                    "n": number,
                    "title": next((seasons[e.season_id].title for e in eps
                                   if e.season_id in seasons), None),
                    "eps": [
                        dict(
                            episode_ref(p, ignored=("episode", p.id) in ignores),
                            line=subs_store.sample_line(p),
                            note=_note(p),
                        )
                        for p in eps
                    ],
                }
            )
        body = {"show": body, "seasons": out_seasons}
    return jsonify(body)


def _note(programme: Programme) -> str | None:
    """The small grey line under an episode. The mockup carried hand-written
    notes ("until 3 Mar 2027"); the real ones come from NRK's own dates."""
    if programme.state == "upcoming" and programme.available_from:
        return "from " + _date(programme.available_from)
    if programme.state == "geo" and programme.available_to:
        return "until " + _date(programme.available_to)
    if programme.state == "failed" and programme.fail_reason:
        return programme.fail_reason
    return None


def _date(value: datetime) -> str:
    from .common import MONTHS

    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


@bp.get("/api/episode/<programme_id>")
def episode(programme_id):
    with get_sessionmaker()() as session:
        p = session.get(Programme, programme_id)
        if p is None:
            return jsonify({"error": "no such episode"}), 404
        show_row = session.get(Show, p.show_id)
        ignores = {(i.scope, i.nrk_id) for i in session.scalars(select(Ignore))}
        lines = subs_store.lines(p)
        body = {
            "ep": episode_ref(p, ignored=("episode", p.id) in ignores),
            "show": (show_ref(show_row, ignored=("show", show_row.id) in ignores,
                               names=category_names(session)) if show_row else None),
            "lines": [{"i": i, "ms": c.start_ms, "t": c.text} for i, c in enumerate(lines)],
        }
    return jsonify(body)


@bp.post("/api/episode/<programme_id>/check-again")
def check_again(programme_id):
    """Ask; do not fetch. The crawler owns every request to NRK, so that the
    one speed limit really does cover "Check again" too (spec "One speed
    limit covers every request to NRK")."""
    with get_sessionmaker()() as session:
        p = session.get(Programme, programme_id)
        if p is None:
            return jsonify({"error": "no such episode"}), 404
        p.recheck_requested_at = datetime.now(timezone.utc)
        p.recheck_result = None
        session.commit()
    return jsonify({"state": "checking"}), 202


@bp.get("/api/episode/<programme_id>/check-again")
def check_again_result(programme_id):
    with get_sessionmaker()() as session:
        p = session.get(Programme, programme_id)
        if p is None:
            return jsonify({"error": "no such episode"}), 404
        if p.recheck_requested_at is not None:
            return jsonify({"state": "checking"})
        return jsonify(
            {
                "state": "done",
                "st": settings_mod.EPISODE_STATE.get(p.state, "wait"),
                "label": p.recheck_result or _still(p.state),
                "lines": p.line_count,
            }
        )


def _still(state: str) -> str:
    return {
        "geo": "Still Norway only",
        "none": "Still none",
        "expired": "Still expired",
        "subtitled": "Subtitles found",
        "upcoming": "Not yet",
        "failed": "Could not be read",
    }.get(state, "Checked")


# --- ignoring --------------------------------------------------------------


@bp.post("/api/ignore")
def add_ignore():
    scope, ident = _scope(request.get_json(silent=True) or {})
    if scope is None:
        return jsonify({"error": "scope must be show or episode"}), 400
    with get_sessionmaker()() as session:
        if session.get(Ignore, (scope, ident)) is None:
            session.add(Ignore(scope=scope, nrk_id=ident))
        _mirror(session, scope, ident, True)
        session.commit()
    return jsonify({"ok": True})


@bp.delete("/api/ignore")
def remove_ignore():
    scope, ident = _scope(request.get_json(silent=True) or request.args)
    if scope is None:
        return jsonify({"error": "scope must be show or episode"}), 400
    with get_sessionmaker()() as session:
        row = session.get(Ignore, (scope, ident))
        if row is not None:
            session.delete(row)
        _mirror(session, scope, ident, False)
        session.commit()
    return jsonify({"ok": True})


def _scope(data):
    scope = (data.get("scope") or "").strip()
    ident = (data.get("id") or "").strip()
    if scope not in ("show", "episode") or not ident:
        return None, None
    return scope, ident


def _mirror(session, scope, ident, on):
    """`ignores` is the record (it survives a rebuild, K14); the flag on the
    row is the convenience the crawler reads so it does not fetch for an
    ignored show. Written together, here, so they cannot disagree."""
    if scope == "show":
        row = session.get(Show, ident)
        if row is not None:
            row.ignored = on
            if not on:
                # "When ignoring ends, it SHALL fetch what was missed" — due
                # now, so the next check picks the show up.
                row.next_check_at = datetime.now(timezone.utc)
    else:
        row = session.get(Programme, ident)
        if row is not None:
            row.ignored = on
