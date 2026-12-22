"""
api/common.py — turning rows into what the page expects.

ONE SERIALISER PER THING, used by every endpoint that mentions it. The search
page, the library, the show page and `/api/links` all speak about the same
shows and episodes, and a second spelling of "what an episode looks like"
would be a second place for the date format to drift.

THE DATE IS FORMATTED HERE, not in the browser. The mockup invented its dates
(`1+e.en*5%28`); the real ones come from NRK. Formatting them on the server
keeps one rule — and keeps the month names out of the page, where they would
be a second list to keep in step with this one.
"""

from __future__ import annotations

from sqlalchemy import select

from db.models import Category, Programme, Show
from nrk import shapes
from settings import EPISODE_STATE, SHOW_STATE

#: The mockup's own `MON` list. English, because that is what the approved
#: screen says.
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def day_month(value) -> str | None:
    return None if value is None else f"{value.day} {MONTHS[value.month - 1]}"


def category_names(session) -> dict:
    """NRK's category ids are slugs — `drama`, `nyheter` — and its names are
    what a person reads. The approved screen says "Drama"; without this the
    whole UI said "drama", which only showed up once a real crawl replaced
    the fixture's hand-made ids. Looked up once per request and passed down,
    rather than joined per row."""
    return {c.id: c.name for c in session.scalars(select(Category))}


def show_ref(show: Show, ignored: bool = False, names: dict | None = None) -> dict:
    return {
        "id": show.id,
        "t": show.title,
        "cat": (names or {}).get(show.category_id, show.category_id),
        "cat_id": show.category_id,
        "art": show.image_url,
        "nn": show.language == "nn",
        "tr": show.translated == "yes",
        "st": "ign" if ignored else SHOW_STATE.get(show.state, "wait"),
    }


def episode_ref(programme: Programme, ignored: bool = False) -> dict:
    return {
        "id": programme.id,
        "show": programme.show_id,
        "sn": programme.season_number,
        "en": programme.episode_number,
        "dated": programme.dated,
        "y": programme.year,
        "date": day_month(programme.aired_on),
        # Minutes, because that is the only unit the page prints. Rounded up:
        # a 44 min 10 s episode is "45 min" on NRK's own page too.
        "m": round((programme.duration_seconds or 0) / 60) or None,
        "st": "ign" if ignored else EPISODE_STATE.get(programme.state, "wait"),
        "lines": programme.line_count,
    }


def collect_refs(session, rows, ctx, names: dict | None = None) -> dict:
    """Everything the page needs about the shows and episodes in `rows`, in
    two queries rather than two per row."""
    names = category_names(session) if names is None else names
    prog_ids = {r.prog for r in rows}
    show_ids = {r.show for r in rows}
    progs = {}
    shows = {}
    if prog_ids:
        for p in session.scalars(select(Programme).where(Programme.id.in_(prog_ids))):
            progs[p.id] = episode_ref(p, ignored=p.id in ctx.ignored_episodes)
            show_ids.add(p.show_id)
    if show_ids:
        for s in session.scalars(select(Show).where(Show.id.in_(show_ids))):
            shows[s.id] = show_ref(s, ignored=s.id in ctx.ignored_shows, names=names)
    return {"shows": shows, "eps": progs}


def hit_row(hit) -> dict:
    return {
        "prog": hit.prog,
        "show": hit.show,
        "cat": hit.cat,
        "year": hit.year,
        "ms": hit.ms,
        "i": hit.i,
        "t": hit.text,
        "tier": hit.tier,
        "nn": hit.nn,
        "tr": hit.tr,
        "exp": hit.expired,
        "count": hit.count,
    }


def nrk_link(programme_id: str, ms: int, lead_seconds: int) -> str:
    """"never before the start" is enforced here, once, so the page, the menu
    and `/api/links` cannot disagree about where a link points."""
    return shapes.watch_url(programme_id, max(0, ms // 1000 - lead_seconds))
