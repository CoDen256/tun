"""
settings.py — the one settings row, and everything derived from it.

WHY THIS IS NOT SPREAD OVER THE API MODULES. Four of them need the same
three things — the operator's category order, the ignores, and the shuffle
seed — and the search engine needs all three as one `Context`. Building that
in one place is what makes "a switched-off category is absent from results,
counts, saved-search news AND links" one rule rather than four.

D151 APPLIES TO THE DATABASE TOO, in spirit: no setting exists as a live
value in two places. The settings row is the only copy; the UI reads it, the
crawler reads it, and nothing caches it across a request.
"""

from __future__ import annotations

from sqlalchemy import select

from db.models import Category, Ignore, Setting, Show
from search.engine import Context, Filters

#: The mockup's segmented controls, and therefore the only values the API
#: accepts. Anything else is a 400 rather than a silently stored string that
#: would make the page render nothing.
SORTS = ("best", "newest", "oldest", "shuffle")
LEADS = (0, 3, 6)
SPEEDS = (0.5, 1.0, 1.5, 2.0, 3.0, 4.0)
LANGS = ("all", "nb", "nn")

#: Episode and show states, in the mockup's own vocabulary. `fail` and `wait`
#: are the two the mockup never had to draw (nothing in it had failed, and
#: everything in it was already downloaded); they take the Failed and Waiting
#: colours the crawler legend already defines, so no new colour enters the
#: palette.
EPISODE_STATE = {
    "subtitled": "sub", "none": "none", "geo": "geo", "expired": "exp",
    "upcoming": "soon", "failed": "fail", "waiting": "wait",
}
SHOW_STATE = {"sub": "sub", "none": "none", "geo": "geo", "exp": "exp", "soon": "soon", "waiting": "wait"}


def get_settings(session) -> Setting:
    """The settings row.

    The first migration inserts it, so in a real kvern this never creates
    anything. The fallback below is for a database built straight from
    `Base.metadata` — the tests — and is deliberately NOT relied on
    elsewhere: two concurrent requests could race on it, which is why the
    migration is the one that really makes the row."""
    row = session.get(Setting, 1)
    if row is None:
        row = Setting(id=1)
        session.add(row)
        session.flush()
    return row


def categories(session, which: str) -> list[Category]:
    order = Category.search_pos if which == "search" else Category.crawl_pos
    return list(session.scalars(select(Category).order_by(order, Category.id)))


def load_context(session) -> Context:
    rows = categories(session, "search")
    ignores = list(session.scalars(select(Ignore)))
    return Context(
        cat_order=[c.id for c in rows],
        cat_on={c.id for c in rows if c.search_on},
        ignored_shows={i.nrk_id for i in ignores if i.scope == "show"},
        ignored_episodes={i.nrk_id for i in ignores if i.scope == "episode"},
        shuffle_seed=get_settings(session).shuffle_seed,
    )


def _flag(args, name: str, default: bool = False) -> bool:
    raw = args.get(name)
    if raw is None:
        return default
    return raw not in ("0", "false", "no", "")


def filters_from_args(args) -> Filters:
    """Exactly the mockup's `F0()` fields, read off the query string — which
    IS the page address (spec "Every search has an address"), so this is also
    what makes a pasted URL reproduce a search."""
    years = None
    y0, y1 = args.get("y0"), args.get("y1")
    if y0 and y1:
        try:
            years = (int(y0), int(y1))
            if years[0] > years[1]:
                years = (years[1], years[0])
        except ValueError:
            years = None
    lang = args.get("lang", "all")
    return Filters(
        cat=[c for c in args.getlist("cat") if c],
        show=[s for s in args.getlist("show") if s],
        y=years,
        lang=lang if lang in LANGS else "all",
        tr=_flag(args, "tr"),
        exp=_flag(args, "exp"),
    )


def filters_from_json(data) -> Filters:
    """The same thing from a saved search's stored object."""
    data = data or {}
    years = data.get("y")
    return Filters(
        cat=list(data.get("cat") or []),
        show=list(data.get("show") or []),
        y=(int(years[0]), int(years[1])) if years else None,
        lang=data.get("lang") if data.get("lang") in LANGS else "all",
        tr=bool(data.get("tr")),
        exp=bool(data.get("exp")),
    )


def describe(session, f: Filters, sort: str) -> str:
    """The second line of a saved search: its filters, in words.

    Computed here rather than in the browser because only the server knows a
    show's title — the mockup had the whole catalogue in memory and could
    write `SH[id].t` inline.
    """
    bits: list[str] = list(f.cat)
    if f.show:
        titles = {
            s.id: s.title for s in session.scalars(select(Show).where(Show.id.in_(f.show)))
        }
        bits += [titles.get(i, i) for i in f.show]
    if f.y:
        bits.append(str(f.y[0]) if f.y[0] == f.y[1] else f"{f.y[0]}–{f.y[1]}")
    if f.lang == "nb":
        bits.append("Bokmål")
    elif f.lang == "nn":
        bits.append("Nynorsk")
    if sort != "best":
        bits.append({"newest": "Newest", "oldest": "Oldest", "shuffle": "Shuffle"}[sort])
    return ", ".join(b for b in bits if b)
