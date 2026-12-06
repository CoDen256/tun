"""
pos.py — the one canonical part-of-speech vocabulary of the smia API, and
the per-provider mapping onto it (provider-contract-unify D2 / IF8).

Thirteen Norwegian values, identical in smia and stabbur. A candidate of
**any** kind carries `pos` as a **list** drawn from them — a list even when
it holds one value, so no client branches on the shape — and omits the key
entirely when the provider attributes no part of speech (never `[]`).

A provider's own vocabulary (dict.cc `noun/adj`, kaikki `conj/intj`,
ordbank `subst/sbu`, ordbokene `CCONJ`, LEXIN `verb_no_partisipp`, NST
`NN`/`VB`) is mapped **inside** smia by `canonical_pos` and never leaks.
`canonical_pos` returns `None` for a tag outside the vocabulary — which is
not the same as "no PoS": such an entry still *has* a known part of speech
and therefore ranks as a **wrong** PoS under a hint (X2).

Gender is not part of this vocabulary. It is display-only and spelled as an
article (`en`, `ei`, `et`, `en/ei`) — see `gender.py`.
"""

from __future__ import annotations

CANONICAL_POS: tuple[str, ...] = (
    "substantiv",
    "verb",
    "adjektiv",
    "adverb",
    "preposisjon",
    "konjunksjon",
    "subjunksjon",
    "pronomen",
    "determinativ",
    "interjeksjon",
    "egennavn",
    "tallord",
    "uttrykk",
)

POS_SET = frozenset(CANONICAL_POS)

# Every source tag this service has met, lowercased, mapped onto the
# thirteen. Several vocabularies share one table deliberately: the tags do
# not collide, and one table is one place to look when a provider grows a
# new tag. Tags that are junk for our purposes (kaikki `prefix`, `suffix`,
# `symbol`, `character`) are deliberately absent — `canonical_pos` returns
# None for them and the caller drops the entry.
_ALIASES: dict[str, str] = {}


def _alias(canonical: str, *tags: str) -> None:
    for tag in tags:
        _ALIASES[tag] = canonical


# fmt: off
_alias("substantiv",
       "substantiv", "subst", "noun", "nn", "n", "s_subst", "sbst")
_alias("verb",
       "verb", "vb", "v", "verb_no_partisipp")
# ST3: `adj past-p`, `adj pres-p` AND the bare participles count as
# `adjektiv` — a dict.cc participle row is a participle used as a modifier
# (`stengt`, `kokende`), and mapping it to `verb` made a `pos: adjektiv`
# hint unable to promote it.
_alias("adjektiv",
       "adjektiv", "adj", "jj", "a", "adj past-p", "adj pres-p", "past-p", "pres-p")
_alias("adverb",
       "adverb", "adv", "ab", "av")
_alias("preposisjon",
       "preposisjon", "prep", "pp", "adp")
_alias("konjunksjon",
       "konjunksjon", "konj", "kn", "conj", "cconj", "cnj", "coordinating conjunction")
_alias("subjunksjon",
       "subjunksjon", "sbu", "sconj", "subjunction", "subordinating conjunction")
_alias("pronomen",
       "pronomen", "pron", "pn", "pro")
_alias("determinativ",
       "determinativ", "det", "dt", "article", "artikkel")
_alias("interjeksjon",
       "interjeksjon", "interj", "intj", "ij", "uo")
_alias("egennavn",
       "egennavn", "propn", "name", "prop", "np")
_alias("tallord",
       "tallord", "num", "numeral", "tall")
_alias("uttrykk",
       "uttrykk", "phrase", "proverb", "prep_phrase", "prep phrase",
       "expression", "idiom", "contraction")
# fmt: on

# kaikki's junk classes: entries of these PoS are dropped by the adapters
# rather than carried with no `pos` (IF8).
DROPPED_SOURCE_POS = frozenset({"prefix", "suffix", "symbol", "character", "letter", "interfix", "particle"})


def canonical_pos(tag: object) -> str | None:
    """One source tag → one canonical value, or None when the tag is
    outside the vocabulary (or empty/absent). Multi-value tags take their
    first recognised token (`adj adv` → adjektiv, DC3/ST3); callers that
    want *both* values call `canonical_pos_list`."""
    if not isinstance(tag, str):
        return None
    key = tag.strip().lower()
    if not key:
        return None
    if key in _ALIASES:
        return _ALIASES[key]
    for token in key.replace("/", " ").split():
        if token in _ALIASES:
            return _ALIASES[token]
    return None


def canonical_pos_list(tag: object) -> list[str]:
    """Every canonical value a source tag names, first-seen order. `adj
    adv` → `["adjektiv", "adverb"]` (ST3: such a row counts for both)."""
    if not isinstance(tag, str):
        return []
    key = tag.strip().lower()
    if not key:
        return []
    if key in _ALIASES:
        return [_ALIASES[key]]
    out: list[str] = []
    for token in key.replace("/", " ").split():
        value = _ALIASES.get(token)
        if value is not None and value not in out:
            out.append(value)
    return out


def is_dropped_source_pos(tag: object) -> bool:
    return isinstance(tag, str) and tag.strip().lower() in DROPPED_SOURCE_POS


class InvalidPosHintError(ValueError):
    pass


def parse_pos_hint(value: object) -> list[str]:
    """The optional `pos` **request** field (D3). Accepts a single value or
    a list of them; every value must be one of the thirteen, else the
    request is rejected. Returns `[]` when absent.

    The hint **orders, never filters**, and it is applied *after* the cache
    read — so it is never part of a request's cache identity.
    """
    if value is None:
        return []
    values = value if isinstance(value, (list, tuple)) else [value]
    out: list[str] = []
    for item in values:
        if not isinstance(item, str) or item not in POS_SET:
            raise InvalidPosHintError(
                f"pos must be one of {', '.join(CANONICAL_POS)}; got {item!r}"
            )
        if item not in out:
            out.append(item)
    return out
