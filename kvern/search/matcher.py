"""
search/matcher.py — the mockup's own matcher, in Python.

A FAITHFUL PORT of `toks` / `hitTok` / `seq` / `matchLine` from
`mockups/kvern-mockup.html`. Not a reimplementation: the browser runs the
original and this runs beside it, so any divergence is a bug in one of them
and the tests compare the two on the same lines.

It is used for two things, and deliberately not for a third:

  * VERIFYING a page of hits. The index answers tier 3 with "all these words
    somewhere in the line", which is a superset of the mockup's rule in
    exactly one case — a query that repeats a word, where the mockup
    requires two DIFFERENT positions. Checking the forty rows that are about
    to be rendered costs nothing and removes the one way a hit could come
    back with nothing marked in it.
  * MARKING, for `/api/links` and for anything else with no browser to do it.

It is NOT used to find hits. Thirty million lines are the index's job.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from subs.vtt import TOKEN_CHARS

from .parser import TOKEN, Group, Part, Term

_wildcards: dict[str, re.Pattern] = {}


@dataclass(frozen=True)
class Tok:
    w: str
    i: int
    n: int


def tokens(text: str) -> list[Tok]:
    """The mockup's `toks`: every run of letters and digits, lowercased, with
    the offset and length the painter needs to put the mark back."""
    return [Tok(w=m.group(0).lower(), i=m.start(), n=len(m.group(0))) for m in TOKEN.finditer(text)]


#: The one class the browser's pattern uses, and Python's exact spelling of
#: it. `parser.wildcard_regex` writes the JS form because the BROWSER is its
#: main consumer; this is the only place that has to know the other spelling,
#: and it takes it from `subs.vtt` rather than approximating it — see the
#: note on `_WORD` in parser.py for what the approximation cost.
_JS_CLASS = "[\\p{L}\\d]*"
_PY_CLASS = TOKEN_CHARS + "*"


def compile_wildcard(pattern: str) -> re.Pattern:
    """The browser's pattern, in Python. Shared with `engine.py`, which uses
    it to turn a wildcard into the list of terms the index actually holds."""
    compiled = _wildcards.get(pattern)
    if compiled is None:
        compiled = re.compile(pattern.replace(_JS_CLASS, _PY_CLASS), re.UNICODE)
        _wildcards[pattern] = compiled
    return compiled


def _pattern(term: Term) -> re.Pattern:
    return compile_wildcard(term.re)


def hit_tok(token: str, term: Term) -> int:
    """2 = exactly as typed (a wildcard counts as exact, K7), 1 = another
    form, 0 = no."""
    if term.re is not None:
        return 2 if _pattern(term).match(token) else 0
    if token == term.w:
        return 2
    return 1 if term.fs and token in term.fs else 0


def seq(toks: list[Tok], terms: list[Term]):
    """The best contiguous window. Returns `(level, positions)` or None.

    `level` is the WEAKEST hit in the window, so a window where every word is
    exactly as typed is 2 and one that needed a form anywhere is 1 — which is
    what separates tier 1 from tier 2.
    """
    best = None
    span = len(terms)
    for i in range(0, max(0, len(toks) - span + 1)):
        level = 2
        at = []
        for j, term in enumerate(terms):
            h = hit_tok(toks[i + j].w, term)
            if not h:
                level = 0
                break
            level = min(level, h)
            at.append((i + j, h))
        if level and (best is None or level > best[0]):
            best = (level, at)
    if span == 1 and best is not None:
        # A single word marks EVERY occurrence in the line, not just the
        # first — the mockup does this so a repeated word is fully yellow.
        at = [(i, h) for i, t in enumerate(toks) if (h := hit_tok(t.w, terms[0]))]
        best = (best[0], at)
    return best


def match_line(toks: list[Tok], group: Group):
    """`(tier, positions)` or None. Tier 1 exact, 2 another form in the same
    order, 3 all the words in any order (spec "Best match ranks exact
    first")."""
    for part in group.not_:
        if seq(toks, part.w):
            return None
    tier = 1
    at: list[tuple[int, int]] = []
    for part in group.must:
        found = seq(toks, part.w)
        if found:
            level, positions = found
            tier = max(tier, 1 if level == 2 else 2)
        elif not part.ex and len(part.w) > 1:
            positions = []
            used = set()
            for term in part.w:
                index = next(
                    (i for i, t in enumerate(toks) if i not in used and hit_tok(t.w, term)), None
                )
                if index is None:
                    return None
                used.add(index)
                positions.append((index, hit_tok(toks[index].w, term)))
            tier = 3
        else:
            return None
        at.extend(positions)
    return tier, at


def best_match(toks: list[Tok], groups: list[Group]):
    """Across `a | b`, a line takes its best tier (design K7)."""
    best = None
    for group in groups:
        found = match_line(toks, group)
        if found and (best is None or found[0] < best[0]):
            best = found
    return best


def marks(text: str, groups: list[Group]) -> list[tuple[int, int, int]]:
    """`(offset, length, level)` per marked word, for callers with no
    browser. The page itself paints from the same structure in JavaScript."""
    toks = tokens(text)
    found = best_match(toks, groups)
    if not found:
        return []
    return [(toks[i].i, toks[i].n, level) for i, level in sorted(set(found[1]))]
