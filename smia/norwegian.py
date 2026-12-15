"""
norwegian.py — the service's Norwegian query-preparation layer. Lives at
the repo root, beside `cache.py`/`registry.py` (design D6), because it is
consumed by several adapters and, eventually, by a route — it registers no
provider of its own.

Preparation here is additive by contract: every function returns extra
variants or a derived form alongside the caller's original, never a
replacement. No function here decides what the caller "really" meant —
that decision is left to provider data (design.md D1).
"""

from __future__ import annotations

import re

_ARTICLES = frozenset({"en", "ei", "et"})


def is_article(token: str) -> bool:
    """The ONE article set (`query-forms-and-spellings` QF1): `en`, `ei`,
    `et`, or any `/`-joined combination of them in any order and count
    (`en/ei`, `ei/en`, `en/et`, `en/ei/et`), compared case-insensitively.
    An article is a gender hint only — never part of a lookup."""
    parts = (token or "").lower().split("/")
    return all(p in _ARTICLES for p in parts)


def is_prefix(token: str) -> bool:
    """An article (bare or slash-joined) or the infinitive marker `å`."""
    return (token or "").lower() == "å" or is_article(token)


def strip_article_prefix(text: str) -> str | None:
    """Strips the leading Norwegian indefinite article or infinitive
    marker, returning the remainder, when the input has 2+ whitespace
    tokens and the first token case-insensitively matches one of
    `en`/`ei`/`et`/`å` or a slash-joined article (`en/ei`, QF1)
    (design D2). Returns `None` otherwise — in
    particular, never strips a bare one-token input, since both `å` and
    `en` are themselves standalone Norwegian nouns."""
    tokens = text.split()
    if len(tokens) < 2:
        return None
    if not is_prefix(tokens[0]):
        return None
    return text.split(maxsplit=1)[1]


def query_variants(text: str) -> list[str]:
    """The cross product of as-given/prefix-stripped x as-given/lowercased,
    flattened original-first and deduplicated preserving first occurrence
    (design D1/D3). The caller's original string is always the first
    element."""
    bases = [text]
    stripped = strip_article_prefix(text)
    if stripped is not None:
        bases.append(stripped)

    variants = []
    for base in bases:
        variants.append(base)
        lowered = base.lower()
        if lowered != base:
            variants.append(lowered)

    seen: set[str] = set()
    result = []
    for variant in variants:
        if variant not in seen:
            seen.add(variant)
            result.append(variant)
    return result


def without_article(text: str) -> str:
    """The query with a leading article (bare or slash-joined) removed,
    when another token follows it; otherwise unchanged (QF1). `å` is kept —
    it is not an article."""
    tokens = text.split()
    if len(tokens) > 1 and is_article(tokens[0]):
        return text.split(maxsplit=1)[1]
    return text


def lookup_variants(text: str) -> list[str]:
    """`query_variants` for a provider lookup (QF1): an article — bare or
    slash-joined — is a gender hint only and is never sent to a provider,
    so a query that starts with one yields the variants of what follows it
    (`en/ei utfordring` -> `["utfordring"]`). Any other query, including an
    `å` infinitive, is `query_variants` unchanged."""
    return query_variants(without_article(text))


_TOKEN_PUNCT_RE = re.compile(r'^[.,!?:;\'"“”‘’()\[\]{}]+|[.,!?:;\'"“”‘’()\[\]{}]+$')


def tokenize(text: str) -> list[str]:
    """Splits a Norwegian phrase into lookup tokens (design D8): whitespace
    split, leading/trailing punctuation stripped per token, hyphenated
    compounds kept whole, digit-only and empty tokens dropped. Does **not**
    apply `strip_article_prefix` — composing the two is the caller's
    choice."""
    tokens = []
    for raw in text.split():
        cleaned = _TOKEN_PUNCT_RE.sub("", raw)
        if not cleaned or cleaned.isdigit():
            continue
        tokens.append(cleaned)
    return tokens


_ANNOTATION_RE = re.compile(r"[\{\[][^}\]]*[\}\]]")


def strip_infinitive_marker(phrase: str) -> str:
    """Strips the leading `å ` infinitive marker, if present. Re-expressed
    in terms of `strip_article_prefix` (design D7) and restricted to `å` so
    that dict.cc's non-infinitive article phrases (e.g. `"en gang"`) are
    left untouched by this dict.cc-facing helper."""
    stripped = strip_article_prefix(phrase)
    if stripped is None:
        return phrase
    if phrase.split()[0].lower() != "å":
        return phrase
    return stripped


def normalize_dictcc_phrase(phrase: str) -> str:
    """For comparing a dict.cc source-language field against the bare query
    word: strips grammar annotations dict.cc appends to the word itself
    (`"kalv {m}"` -> `"kalv"`) and the verb infinitive marker (`"å komme"`
    -> `"komme"`), so a direct word match isn't mistaken for a distinct
    phrase just because of that annotation/marker."""
    return strip_infinitive_marker(_ANNOTATION_RE.sub("", phrase).strip()).strip().lower()


def display_dictcc_phrase(phrase: str) -> str:
    """For showing a source phrase as context: only strips the infinitive
    marker (annotations like "{m}" are kept — they're part of what's
    actually being displayed, unlike in `normalize_dictcc_phrase`)."""
    return strip_infinitive_marker(phrase)


# --- match keys (tts-candidate-matching) -----------------------------------
#
# ONE normalisation, applied to both sides of a fuzzy match: at import to the
# stored word (`pygmalion_audio.match_key`) and at lookup to the query. It is
# a matching key only — never shown, never returned; the caller always sees
# the stored text verbatim as `context`.

_MATCH_PREFIXES = {"å", "en", "ei", "et", "ein", "eit"}
_PAREN_RE = re.compile(r"\([^)]*\)")
_PLUS_RE = re.compile(r"\s*\+\s*")
_EDGE_PUNCT_RE = re.compile(r"^[\W_]+|[\W_]+$")

# Trailing tokens dropped by `strip_trailing_particles`: verb particles,
# prepositions and the reflexive. The design's required core is
# `opp ned ut inn av på til med seg om fram frem bort igjen over`; the rest
# are the other common Norwegian particle/preposition tails.
TRAILING_PARTICLES = frozenset(
    "opp ned ut inn av på til med seg om fram frem bort igjen over "
    "fra for etter tilbake hjem unna mot ved".split()
)


def normalize_match_key(text: str) -> str:
    """The fuzzy match key: casefolded; parenthesised annotations dropped
    (`deres (3. person)` -> `deres`); ` + ` compounds joined, doubled spaces
    tolerated (`flagg  + stang` -> `flaggstang`); whitespace collapsed;
    surrounding punctuation dropped (`Hva heter du?` -> `hva heter du`); and
    ONE leading `å`/`en`/`ei`/`et`/`ein`/`eit` dropped — only when another
    token follows it, since `en` and `å` are words on their own."""
    s = _PAREN_RE.sub(" ", text.casefold())
    s = _PLUS_RE.sub("", s)
    s = " ".join(s.split())
    s = _EDGE_PUNCT_RE.sub("", s)
    tokens = s.split(" ")
    if len(tokens) > 1 and (tokens[0] in _MATCH_PREFIXES or is_article(tokens[0])):
        s = _EDGE_PUNCT_RE.sub("", " ".join(tokens[1:]))
    return s


def strip_trailing_particles(key: str) -> str:
    """Drops trailing particle/preposition/reflexive tokens from an already
    normalised key (`stille opp` -> `stille`, `glede seg over` -> `glede`),
    always keeping at least the first token."""
    tokens = key.split(" ")
    while len(tokens) > 1 and tokens[-1] in TRAILING_PARTICLES:
        tokens.pop()
    return " ".join(tokens)


# --- the one query parser (provider-contract-unify X1, IF2; AF5) -----------
#
# Every kind takes the note's text as written in `query`, and smia reads it
# (the stabbur note-text convention): a parenthesised part is the
# COMPLEMENT (a preposition or any optional extra, never used for lookup); a
# leading `å` marks a verb; a leading `en`/`ei`/`et`/`en/ei` marks a noun and
# *is* the gender hint (D2b — there is no `gender` request field); everything
# after the first word outside parentheses is the PARTICLE (`seg ned`), and
# since only verbs take an unparenthesised tail, a multi-word query reads as
# a verb with or without `å`. An inflected form is NEVER resolved to its
# lemma here (X1).

from typing import NamedTuple  # noqa: E402

_PARENS_RE = re.compile(r"\(([^)]*)\)")


class ParsedQuery(NamedTuple):
    """`base`  — what a provider is asked for: parentheses, the infinitive
                 marker and the article removed, the particle kept
                 (`å stille opp (med)` -> `stille opp`).
    `head`   — the first word, without its particle (`stille`).
    `particle` — everything after the head outside parentheses
                 (`opp`, `seg ned`), or None.
    `article` — `en`/`ei`/`et` or a slash-joined article (`en/ei`,
                 `ei/en`, `en/et`, QF1) read off the front of the query, as
                 typed: the gender hint, display-only everywhere else.
    `pos`    — the part of speech the *text* asserts (`verb` for `å …` or a
                 particle, `substantiv` for an article), else None. An
                 explicit `pos` request hint beats it for ordering (IF2).
    `complement` — the parenthesised part(s), or None.
    """

    base: str
    head: str
    particle: str | None
    article: str | None
    pos: str | None
    complement: str | None = None


def parse_query(query: str) -> ParsedQuery:
    query = query or ""
    complements = [c.strip() for c in _PARENS_RE.findall(query) if c.strip()]
    complement = " ".join(complements) or None
    cleaned = " ".join(_PARENS_RE.sub(" ", query).split())
    article: str | None = None
    pos: str | None = None

    tokens = cleaned.split()
    if len(tokens) > 1 and is_prefix(tokens[0]):
        first = tokens[0]
        tokens = tokens[1:]
        if first.lower() == "å":
            pos = "verb"
        else:
            article = first
            pos = "substantiv"

    particle = None
    base = " ".join(tokens)
    head = tokens[0] if tokens else ""
    if len(tokens) > 1:
        if article:
            # AF5: an article means substantiv. The rest is part of the
            # noun phrase (`en stor bil`), never a verb particle.
            head = base
        else:
            particle = " ".join(tokens[1:])
            pos = "verb"
    return ParsedQuery(
        base=base, head=head, particle=particle, article=article, pos=pos, complement=complement
    )


def detected_from(parsed: ParsedQuery) -> dict:
    """`/inflections`' `detected` (AF5): what the TEXT says and nothing
    else — absent keys are omitted, never null."""
    out: dict = {}
    if parsed.pos:
        out["pos"] = parsed.pos
    if parsed.head:
        out["lemma"] = parsed.head
    if parsed.article:
        out["article"] = parsed.article
    if parsed.particle:
        out["particle"] = parsed.particle
    if parsed.complement:
        out["complement"] = parsed.complement
    return out


def normalise_phrase(phrase: str) -> str:
    """The HEADWORD comparison form, shared by every `/tts` provider
    (`tts-afterfixes` TA7): the bare phrase, casefolded, with a leading
    `å`/`en`/`ei`/`et` removed and surrounding punctuation stripped.

    A particle is **kept** — `stille` and `stille om` are different
    headwords, which is what stops `stille opp` from being answered with a
    recording of `stille`. Applied to BOTH sides of a match, so `å stille`
    (dict.cc) and `stille` (the query) are the same phrase."""
    tokens = " ".join((phrase or "").split()).casefold().split(" ")
    if len(tokens) > 1 and is_prefix(tokens[0]):
        tokens = tokens[1:]
    return " ".join(tokens).strip(" .!?")


def contains_words(haystack: str, needle: str) -> bool:
    """TA7's containment test between two ALREADY-normalised forms.

    Compared on whole words, so `stille` matches `stille om` and never
    `stillas`, and `stille om` never matches the bare `stille`. Which
    normalisation the two sides share is the caller's choice: dict.cc
    compares `normalise_phrase` forms, pygmalion compares the
    `normalize_match_key` forms its rows are indexed on (so `bok + handel`
    and `bokhandel` are still the same word).
    """
    if not needle or not haystack:
        return False
    hay = haystack.split(" ")
    ndl = needle.split(" ")
    if len(ndl) > len(hay):
        return False
    return any(hay[i:i + len(ndl)] == ndl for i in range(len(hay) - len(ndl) + 1))


def contains_headword(transcript: str, wanted: str) -> bool:
    """TA7's containment rule: a recording is offered when its transcript
    CONTAINS the query's headword, never when it is a subset of it.
    `wanted` is already a `normalise_phrase` form."""
    return contains_words(normalise_phrase(transcript), wanted)


_PROVIDER_PARENS_RE = re.compile(r"\([^)]*\)")


def provider_headword(phrase: str) -> str:
    """The comparison form for a PROVIDER's own stored headword
    (`definitions-split` DF7, `norwegian-input`): every parenthesised group
    removed, then `normalise_phrase`.

    LEXIN records an optional complement inside its oppslagsord
    (`stille opp (for)`), so `å stille opp` must reach it. No other partial
    match is introduced — the particle is still significant, and a stored
    headword carrying extra words OUTSIDE parentheses (`stille opp noen`)
    still does not match.

    This is the provider's side only. The QUERY's own parentheses keep
    their `parse_query` reading as the `complement` (`inflections-afterfixes`
    AF5), untouched."""
    return normalise_phrase(_PROVIDER_PARENS_RE.sub(" ", phrase or ""))
