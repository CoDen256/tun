"""
api/links_api.py — `GET /api/links` (spec kvern-links, design K15).

THE LAST STAGE, and the only route another service calls. smia asks "where is
this said on NRK" and gets addresses a person can open.

IT IS THE SEARCH PAGE, NOT A SECOND SEARCH. The same parser, the same
ranking, the same default filters, the same ignores and the same switched-off
categories — because `Engine` and `load_context` are the ones the page uses.
A second implementation here would be a second set of answers to maintain,
and the spec's "the first link is the line the search page shows first" would
be a coincidence rather than a consequence.

UNAVAILABILITY IS SAID, NOT FAKED (spec "Unavailability is quick and
clear"). With the database down the shared db-guard answers 503 before this
runs; with the index missing it answers 503 here. Neither ever answers a
successful empty list, because a caller cannot tell that apart from "nothing
matches" — and smia would then quietly drop the link for ever.
"""

from __future__ import annotations

import os
from urllib.parse import urlencode

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select

import settings as settings_mod
from db.models import Programme, Show
from db.session import get_sessionmaker
from pyservice.prefix import forwarded_prefix
from search.forms import forms_for

from .common import MONTHS, nrk_link

bp = Blueprint("links_api", __name__)

DEFAULT_LIMIT = 5
MAX_LIMIT = 50


@bp.get("/api/links")
def links():
    query = (request.args.get("q") or "").strip()
    try:
        limit = max(1, min(MAX_LIMIT, int(request.args.get("limit", DEFAULT_LIMIT))))
    except (TypeError, ValueError):
        limit = DEFAULT_LIMIT

    engine = current_app.extensions["kvern"]["engine"]
    if not engine.store.ready():
        return (
            jsonify(
                {
                    "error": "search unavailable",
                    "detail": "kvern has nothing indexed yet; leave the link out.",
                }
            ),
            503,
        )

    with get_sessionmaker()() as session:
        ctx = settings_mod.load_context(session)
        s = settings_mod.get_settings(session)
        parsed = engine.parse(lambda words: forms_for(session, words), query)
        if parsed.is_empty():
            return jsonify({"q": query, "total": 0, "search_url": _search_url(query), "links": []})

        # One line per show, which is exactly "lines come from different
        # shows as long as there are enough" — and when there are not, the
        # flat fallback below fills the rest from the best remaining lines.
        f = settings_mod.Filters()
        grouped = engine.search(parsed, f, ctx, sort="best", group=True, limit=limit, with_counts=True)
        rows = list(grouped["rows"])
        if len(rows) < limit and grouped["total"] > len(rows):
            flat = engine.search(parsed, f, ctx, sort="best", group=False, limit=limit * 4)
            seen = {(r.prog, r.i) for r in rows}
            for row in flat["rows"]:
                if (row.prog, row.i) in seen:
                    continue
                rows.append(row)
                if len(rows) >= limit:
                    break

        progs = {}
        shows = {}
        if rows:
            progs = {
                p.id: p
                for p in session.scalars(select(Programme).where(Programme.id.in_({r.prog for r in rows})))
            }
            shows = {
                s_.id: s_
                for s_ in session.scalars(select(Show).where(Show.id.in_({r.show for r in rows})))
            }

        out = []
        for row in rows[:limit]:
            programme = progs.get(row.prog)
            show = shows.get(row.show)
            out.append(
                {
                    "t": row.text,
                    "show": show.title if show else row.show,
                    "episode": _episode_label(programme),
                    "date": programme.aired_on.isoformat() if programme and programme.aired_on else None,
                    "ms": row.ms,
                    "lang": "nn" if row.nn else "nb",
                    "url": nrk_link(row.prog, row.ms, s.lead_seconds),
                }
            )

    return jsonify({"q": query, "total": grouped["total"], "search_url": _search_url(query), "links": out})


def _episode_label(programme) -> str | None:
    if programme is None:
        return None
    if programme.dated and programme.aired_on:
        d = programme.aired_on
        return f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    if programme.season_number and programme.episode_number:
        return f"S{programme.season_number} E{programme.episode_number}, {programme.year}"
    return programme.title or None


def _search_url(query: str) -> str:
    """The address of the full search in kvern, AS THE BROWSER SEES IT.

    `KVERN_PUBLIC_URL` (kvern/compose.yaml) makes it absolute for every
    caller: smia calls from inside the stack, with no gateway and so no
    forwarded prefix, and hands this address to a browser
    (kvern-link-provider KL7). Without it, the gateway's prefix is all this
    process knows."""
    base = os.environ.get("KVERN_PUBLIC_URL", "").strip().rstrip("/") or forwarded_prefix()
    return f"{base}/?{urlencode({'q': query})}"
