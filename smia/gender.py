"""
gender.py — gender as an **article**, display-only (provider-contract-unify
D2b).

No kind accepts a `gender` request field. A gender hint reaches smia as the
article inside `query` (`en fyr`, `ei bok`, `et lys`), which smia reads and
strips itself. A candidate describing a Norwegian noun reports `gender` as
a **list** whose every element is one of `en`, `ei`, `et`, `en/ei`
(candidate-contract, amended 2026-12-06 — the same list shape `pos` uses,
because one answer can serve several entries). Callers join it with ` / `
to render it beside the PoS badge and never group, filter or order on it.
A pre-joined string is never emitted: it is outside this vocabulary, so
`gender_matches` could never match it and the gender tiebreak never fired. The `m`/`f`/`n`/`m/f` spelling is
gone from the API and survives only inside the dict.cc and LEXIN adapters,
whose sources use it.
"""

from __future__ import annotations

ARTICLES: tuple[str, ...] = ("en", "ei", "et", "en/ei")

# source spelling -> article. `{m/f}` (dict.cc) and `f or m` (kaikki) are
# the one lemma that takes either article.
_SOURCE_GENDER = {
    "m": "en",
    "mask": "en",
    "masc": "en",
    "f": "ei",
    "fem": "ei",
    "n": "et",
    "neut": "et",
    "nøyt": "et",
    "m/f": "en/ei",
    "f/m": "en/ei",
    "m / f": "en/ei",
    "f or m": "en/ei",
    "m or f": "en/ei",
    "en": "en",
    "ei": "ei",
    "et": "et",
    "en/ei": "en/ei",
    "ei/en": "en/ei",
}


def article_for(source: object) -> str | None:
    """A source gender mark (`{m}`, `f or m`, or already an article) → the
    article vocabulary. None when the mark is unknown or absent."""
    if not isinstance(source, str):
        return None
    key = source.strip().strip("{}").lower()
    return _SOURCE_GENDER.get(key)


def merge_articles(articles) -> str | None:
    """`en` + `ei` seen on one lemma is one `en/ei` class (IF4). Returns ONE
    article — it is the gender *class* of a candidate, not a candidate's
    `gender` field, which is a list. The ` / ` fallback below is for genders
    that are not one class and must never reach a payload."""
    kept = [a for a in dict.fromkeys(articles) if a]
    if not kept:
        return None
    if len(kept) == 1:
        return kept[0]
    if set(kept) <= {"en", "ei", "en/ei"}:
        return "en/ei"
    return " / ".join(kept)


def gender_matches(hint: str | None, candidate: object) -> bool:
    """`en` matches `en` and `en/ei`; `ei` matches `ei` and `en/ei`; `et`
    matches `et` only (T2). Any slash article matches the values sharing
    one of its parts (`ei/en` ~ `en`, `en/et` ~ `et`, QF1). No hint matches nothing — the caller treats the
    dimension as neutral instead."""
    if not hint:
        return False
    values = candidate if isinstance(candidate, (list, tuple)) else [candidate]
    for value in values:
        if not isinstance(value, str):
            continue
        if value == hint:
            return True
        # A slash article on either side is the set of its parts (QF1:
        # `ei/en`, `en/et`, `en/ei/et` are articles as `en/ei` is), and
        # any shared part matches — exactly T2 for `en/ei`.
        if set(value.lower().split("/")) & set(hint.lower().split("/")):
            return True
    return False
