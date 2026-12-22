"""
crawl/field.py — the map of the crawl (design K12).

THE RULE, VERBATIM: "One square is 100 programmes. For each finished 100, the
square takes the state that is furthest behind its true share so far.
Colours therefore match the real proportions, squares never change after they
appear, and the result is the mixed picture of the mockup."

TWO REQUIREMENTS THAT PULL AGAINST EACH OTHER, and why this is the shape that
satisfies both:

  * "60% of a category's finished programmes are subtitled -> 60% of its
    finished squares have that colour, to the nearest square" (spec
    kvern-ui). A square must therefore be allocated against the running
    proportions, not against the hundred it covers — a hundred that happened
    to be all news would otherwise paint a solid block the category never
    had.
  * "Squares never change after they appear." So the allocation cannot be
    recomputed from today's totals. It is DECIDED ONCE, at the moment the
    hundredth programme of that square finished, and stored in
    `Category.cells` as one character.

The largest-remainder rule below is what makes those two compatible: each new
square goes to whichever state is furthest BELOW the share it ought to have
by now. Any state that is over-represented in the squares so far is passed
over until the counts catch up with it, so the error never accumulates — the
drawn proportions track the true ones to within one square, for ever, with
no square ever rewritten.

Measured in `tests/test_states.py` against the spec's own 60% scenario and
against a mix that shifts halfway through a category.
"""

from __future__ import annotations

from collections.abc import Mapping

#: One character per state, in the crawler legend's own order (`api/crawler_api.py`
#: LEGEND, minus `w`): a square is only ever drawn for FINISHED programmes,
#: and `waiting` is the one state that means not finished.
#:
#: The order is also the tie-break. Two states equally far behind is common
#: at the very start of a category (everything is 0), and a tie broken by
#: dict iteration order would make the first squares of a crawl depend on
#: which rows Postgres happened to return first.
STATES = ("s", "n", "g", "f")

#: Design K12: "One square is 100 programmes."
PER_CELL = 100


def _deficit(counts: Mapping[str, int], cells: str, state: str, total: int, drawn: int) -> float:
    """How far below its true share this state's squares are, counted in
    squares. Positive means under-drawn."""
    share = counts.get(state, 0) / total
    return share * (drawn + 1) - cells.count(state)


def next_cell(cells: str, counts: Mapping[str, int]) -> str | None:
    """The character for one more square, or None when nothing has finished.

    `counts` is the category's finished programmes per legend key AT THIS
    MOMENT — the whole point of K12 is that this is the only moment that ever
    decides this square.
    """
    total = sum(max(0, int(counts.get(k, 0))) for k in STATES)
    if total <= 0:
        return None
    drawn = len(cells)
    # Largest remainder: the state furthest below the share it should hold
    # after this square is drawn. Ties go to the earlier state in STATES.
    return max(STATES, key=lambda s: (_deficit(counts, cells, s, total, drawn), -STATES.index(s)))


def grow(cells: str, done: int, counts: Mapping[str, int]) -> str:
    """`cells` extended to cover `done` finished programmes.

    Normally appends at most one square — the crawler calls this after every
    finished programme. It appends several when a run of catalogue-settled
    programmes (Norway-only and expired episodes cost no request, design K5)
    finished a whole square between two calls, and all of them are then
    decided from the same counts, which is the best that can be said about a
    moment nobody was watching.

    Never shortens. A square that exists is a square that was decided, and
    `done` going down — a restore, a deleted show — must not repaint history.
    """
    cells = cells or ""
    wanted = max(0, int(done)) // PER_CELL
    while len(cells) < wanted:
        char = next_cell(cells, counts)
        if char is None:
            break
        cells += char
    return cells


def legend_key(state: str, has_lines: bool) -> str:
    """A programme state as the square it is drawn in.

    The same mapping `api/crawler_api.py` applies to its counts, and it has to
    stay the same one: an `expired` programme whose subtitles kvern holds is
    drawn as subtitled there, so a square that called it `n` would make the
    legend's numbers disagree with the picture beside them.

    Returns `"w"` — Waiting — for a programme that is not finished. The two
    callers want different things from that and BOTH are served here, which
    is the whole reason there is one function:

      * the crawler page's legend counts waiting programmes, as its own
        colour (`api/crawler_api.py`);
      * `grow` must never be told about one, and its caller filters them out
        before asking.

    An earlier version returned `""` for it, because its only caller then was
    `grow`. Making this the one definition without reading it that far
    turned the crawler page into a 500 for the whole of any crawl — there is
    always a waiting programme while one is running. One definition is right;
    assuming two copies are identical because they look it is not.
    """
    if state == "subtitled":
        return "s"
    if state == "expired":
        return "s" if has_lines else "n"
    if state in ("none", "upcoming"):
        return "n"
    if state == "geo":
        return "g"
    if state == "failed":
        return "f"
    return "w"
