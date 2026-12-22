"""
api/search_api.py — the search page's data (spec kvern-search, API.md).

THE SPLIT BETWEEN HERE AND THE BROWSER. The server finds and ranks; the
browser marks. `query.groups` goes back to the page verbatim and the page
runs the mockup's own `matchLine` over it, so the yellow is decided by the
same resolved query the ranking used. Nothing else about a hit is computed
twice.

WHY THE FACETS ARE A SEPARATE ROUTE. They are asked for when a popover
opens, not on every keystroke — and they are four aggregations the typing
path must not pay for. `/api/search` returns only what the page always draws:
the rows, the total, and the year chart.
"""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func, select

import settings as settings_mod
from db.models import RecentSearch, SavedSearch, Show
from db.session import get_sessionmaker
from search.forms import forms_for

from .common import collect_refs, hit_row

bp = Blueprint("search_api", __name__)

MAX_LIMIT = 400
RECENT_KEPT = 7


def _epoch(value) -> int:
    """Seconds since the epoch, for a column that may come back naive.

    Postgres hands back an aware datetime for `DateTime(timezone=True)`;
    SQLite — which the API tests run on — hands back a naive one in UTC, and
    `datetime.timestamp()` then reads it as LOCAL time. An hour's offset
    turned every line indexed in the last hour into "new" on a saved search
    that had just been created. Said once here rather than trusted at the
    call site.
    """
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return int(value.timestamp())


def engine():
    return current_app.extensions["kvern"]["engine"]


def _parsed(session, text, off):
    return engine().parse(lambda words: forms_for(session, words), text, off)


def _off(args) -> set:
    raw = args.get("off", "")
    return {w for w in raw.split(",") if w}


def _int(args, name, default, lo, hi):
    try:
        return max(lo, min(hi, int(args.get(name, default))))
    except (TypeError, ValueError):
        return default


@bp.get("/api/search")
def search():
    args = request.args
    text = args.get("q", "")
    f = settings_mod.filters_from_args(args)
    sort = args.get("sort", "best")
    if sort not in settings_mod.SORTS:
        sort = "best"
    group = args.get("group", "1") not in ("0", "false")
    limit = _int(args, "limit", 40, 1, MAX_LIMIT)
    offset = _int(args, "offset", 0, 0, 10_000)

    # The PAGE asks for rows here and for the numbers beside them from
    # `/api/search/counts`, because on a full corpus the counts are an order
    # of magnitude dearer than the rows — see `Engine.search`. Everything
    # that is not a page passes `counts=1` and gets one answer.
    with_counts = args.get("counts") == "1"

    with get_sessionmaker()() as session:
        ctx = settings_mod.load_context(session)
        parsed = _parsed(session, text, _off(args))
        result = engine().search(parsed, f, ctx, sort=sort, group=group, limit=limit,
                                 offset=offset, with_counts=with_counts)
        refs = collect_refs(session, result["rows"], ctx)
        body = {
            "total": result["total"],
            "shows": result["shows"],
            "rows": [hit_row(h) for h in result["rows"]],
            "more": result["more"],
            "years": result["years"],
            "ready": result["ready"],
            "counted": result["counted"],
            "query": {
                "groups": [g.as_json() for g in parsed.groups],
                "words": parsed.words,
                "forms": _form_chips(parsed),
                "show_match": _show_match(session, text, ctx),
            },
        }
        if with_counts and result["total"] == 0 and not parsed.is_empty():
            body["empty"] = engine().suggestions(parsed, f, ctx) + _other_queries(session, text, f, ctx)
        body["refs"] = refs
    return jsonify(body)


@bp.get("/api/search/counts")
def search_counts():
    """The numbers: the total, how many shows, the year chart, and how many
    lines each show has. One aggregation, and the page fills them in when
    they arrive (design.md, "Risks": results first, counts follow)."""
    args = request.args
    text = args.get("q", "")
    f = settings_mod.filters_from_args(args)
    with get_sessionmaker()() as session:
        ctx = settings_mod.load_context(session)
        parsed = _parsed(session, text, _off(args))
        body = engine().counts(parsed, f, ctx)
        if body["total"] == 0 and not parsed.is_empty():
            body["empty"] = engine().suggestions(parsed, f, ctx) + _other_queries(session, text, f, ctx)
    return jsonify(body)


def _other_queries(session, text: str, f, ctx) -> list:
    """The two ways out that change the QUERY rather than a filter (the
    mockup's `nil()`): drop the quotes, or look inside longer words. They
    cannot come from the engine's `suggestions`, which varies filters over
    one parsed query — these are different queries, so each is parsed and
    counted here."""
    out = []
    tries = []
    if '"' in text:
        tries.append(("Match every word form", text.replace('"', "")))
    bare = text.strip()
    if bare and all(ch.isalpha() for ch in bare) and len(bare) >= 3:
        tries.append((f"Look inside longer words: *{bare}*", f"*{bare}*"))
    for label, alternative in tries:
        other = _parsed(session, alternative, set())
        if other.is_empty():
            continue
        n = engine().search(other, f, ctx, group=False, limit=1)["total"]
        if n:
            out.append({"label": label, "key": "q:" + alternative, "n": n})
    return out


def _form_chips(parsed) -> dict:
    """Only words with more than one form get a chip — the mockup's rule. The
    order is the server's: typed form first, then by how often each occurs in
    the subtitles (K8)."""
    out = {}
    for group in parsed.groups:
        for part in group.must:
            if part.ex:
                continue
            for term in part.w:
                if term.re or not term.fs or len(term.fs) < 2:
                    continue
                out.setdefault(term.w, list(term.fs))
    return out


def _show_match(session, text: str, ctx):
    """"Query names a show" — the button beside the word forms. The mockup
    matched any substring of a title; three characters is the floor, as
    there, so that typing `e` does not offer a show."""
    needle = (text or "").strip().lower()
    if len(needle) < 3:
        return None
    row = session.scalars(
        select(Show)
        .where(func.lower(Show.title).contains(needle))
        .order_by(func.length(Show.title), Show.title)
        .limit(1)
    ).first()
    if row is None:
        return None
    from .common import category_names, show_ref

    return show_ref(row, ignored=row.id in ctx.ignored_shows, names=category_names(session))


@bp.get("/api/search/facets")
def facets():
    args = request.args
    with get_sessionmaker()() as session:
        ctx = settings_mod.load_context(session)
        parsed = _parsed(session, args.get("q", ""), _off(args))
        f = settings_mod.filters_from_args(args)
        body = engine().facets(parsed, f, ctx)
        names = __import__("api.common", fromlist=["category_names"]).category_names(session)
        for row in body["cat"]:
            row["t"] = names.get(row["k"], row["k"])
        ids = [s["k"] for s in body["show"]] + list(f.show)
        titles = {}
        if ids:
            titles = {s.id: s.title for s in session.scalars(select(Show).where(Show.id.in_(ids)))}
        for row in body["show"]:
            row["t"] = titles.get(row["k"], row["k"])
        # A show chosen as a filter but with no hits under the others must
        # stay listed, or there would be no way to untick it from the popover.
        known = {row["k"] for row in body["show"]}
        for sid in f.show:
            if sid not in known:
                body["show"].append({"k": sid, "t": titles.get(sid, sid), "n": 0})
    return jsonify(body)


# --- saved and recent ------------------------------------------------------


@bp.get("/api/saved")
def saved_list():
    with get_sessionmaker()() as session:
        ctx = settings_mod.load_context(session)
        rows = list(session.scalars(select(SavedSearch).order_by(SavedSearch.position, SavedSearch.id)))
        out = []
        for row in rows:
            f = settings_mod.filters_from_json(row.filters)
            parsed = _parsed(session, row.query, set(row.off_forms or []))
            out.append(
                {
                    "id": row.id,
                    "q": row.query,
                    "off": list(row.off_forms or []),
                    "f": f.as_json(),
                    "sort": row.sort,
                    "desc": settings_mod.describe(session, f, row.sort),
                    "new": engine().new_since(parsed, f, ctx, _epoch(row.last_opened_at)),
                }
            )
    return jsonify(out)


@bp.post("/api/saved")
def saved_add():
    data = request.get_json(silent=True) or {}
    query = (data.get("q") or "").strip()
    if not query:
        return jsonify({"error": "empty query"}), 400
    sort = data.get("sort") if data.get("sort") in settings_mod.SORTS else "best"
    with get_sessionmaker()() as session:
        # Newest first, as the star puts it at the top of the list.
        session.execute(
            SavedSearch.__table__.update().values(position=SavedSearch.position + 1)
        )
        row = SavedSearch(
            query=query,
            off_forms=list(data.get("off") or []),
            filters=settings_mod.filters_from_json(data.get("f")).as_json(),
            sort=sort,
            position=0,
        )
        session.add(row)
        session.commit()
        return jsonify({"id": row.id}), 201


@bp.post("/api/saved/<int:saved_id>/open")
def saved_open(saved_id):
    """Opening it resets "N new" — and does so by moving the watermark, not
    by zeroing a counter, so the next check's lines are news again."""
    with get_sessionmaker()() as session:
        row = session.get(SavedSearch, saved_id)
        if row is None:
            return jsonify({"error": "no such saved search"}), 404
        row.last_opened_at = datetime.now(timezone.utc)
        session.commit()
    return jsonify({"ok": True})


@bp.delete("/api/saved/<int:saved_id>")
def saved_remove(saved_id):
    with get_sessionmaker()() as session:
        row = session.get(SavedSearch, saved_id)
        if row is None:
            return jsonify({"error": "no such saved search"}), 404
        session.delete(row)
        session.commit()
    return jsonify({"ok": True})


#: Newest first, and `id` breaks a tie. Two searches a second apart are not
#: hypothetical — typing `?` and clicking two examples does it — and
#: `CURRENT_TIMESTAMP` has only second resolution on SQLite, so without the
#: tie-break the trim below could delete the one just typed.
_RECENT_ORDER = (RecentSearch.used_at.desc(), RecentSearch.id.desc())


@bp.get("/api/recent")
def recent_list():
    with get_sessionmaker()() as session:
        rows = session.scalars(select(RecentSearch).order_by(*_RECENT_ORDER).limit(RECENT_KEPT))
        return jsonify([r.query for r in rows])


@bp.post("/api/recent")
def recent_add():
    query = ((request.get_json(silent=True) or {}).get("q") or "").strip()
    if not query:
        return jsonify({"ok": True})
    with get_sessionmaker()() as session:
        now = datetime.now(timezone.utc)
        row = session.scalars(select(RecentSearch).where(RecentSearch.query == query)).first()
        if row is None:
            row = RecentSearch(query=query, used_at=now)
            session.add(row)
        else:
            row.used_at = now
        session.flush()
        # Trimmed on write, so the table IS the list of seven and no reader
        # has to deduplicate a log.
        keep = [
            r.id
            for r in session.scalars(select(RecentSearch).order_by(*_RECENT_ORDER).limit(RECENT_KEPT))
        ]
        if keep:
            session.execute(
                RecentSearch.__table__.delete().where(RecentSearch.id.notin_(keep))
            )
        session.commit()
    return jsonify({"ok": True})
