"""
adapters/_ordbokene.py — shared client for ordbokene (`ord.uib.no`), used by
the `ordbokene` /examples and /definitions adapters
(`ordbokene-definitions` OB9). Not an adapter: nothing registers from here.

Two calls answer a lookup: `/api/articles?w=…&dict=…` returns article ids,
then `/{dict}/article/{id}.json` returns one article. ordbokene resolves
inflection server-side, so the id list can name lemmas other than the queried
one — each caller decides what to do with that (`/examples` welcomes it,
`/definitions` filters on an exact headword, OB6).

An article's text is written with `$` placeholders filled from the node's own
`items[]`. These item kinds appear:

- `usage` — the exact inflected form, carried in `text`;
- `article_ref` — a cross-reference, resolved to the referenced **lemma
  alone**. ordbokene also publishes `hgno` and `definition_order` beside it,
  which its own web page renders as the `stanse (2II, 2)` decorations; those
  fields are deliberately never read (OB2);
- `entity` — one of ordbokene's own abbreviations, expanded through
  `concepts.json`;
- `relation` — a connective between alternatives (`motsi $ spotte`). `el`
  ("eller") is written `/` with no space on either side (`motsi/spotte`,
  `dictionary-adapter-fixes` DA2.5, the slash being how alternatives are
  written everywhere else in the senses); any other id expands through
  `concepts.json` like an abbreviation. It is never an empty string;
- `grammar`, `domain` and any other kind that carries only an `id` —
  expanded through `concepts.json` too (`ordbokene-sense-splitting` OS6:
  `dyr`'s `brukt som $` used to come out as `brukt som`).

The abbreviations used to be a 12-entry map hand-written in
`ordbokene_examples.py`, covering only the part-of-speech ids and falling
back to the raw id on a miss — so `/examples` emitted `t_forsk_f` and `e_l`
as literal strings in its sense text. ordbokene publishes the whole
vocabulary (424 entries, each with a `class`), which is the authority here.
"""

from __future__ import annotations

import threading

import requests

from cache import ProviderLookupError
from pos import canonical_pos

BASE_URL = "https://ord.uib.no"
DICT_FOR_LANG = {"nb": "bm", "nn": "nn"}
_TIMEOUT = 5

PARADIGM_POS = {
    "VERB": "verb",
    "NOUN": "substantiv",
    "ADJ": "adjektiv",
    "ADV": "adverb",
    "PREP": "preposisjon",
    "CCONJ": "konjunksjon",
    "SCONJ": "subjunksjon",
    "PRON": "pronomen",
    "DET": "determinativ",
    "INTJ": "interjeksjon",
    "PROPN": "egennavn",
    "NUM": "tallord",
}

# OB5 — the article, read off the paradigm's own gender tag rather than
# guessed from the inflection class.
PARADIGM_GENDER = {"Masc": "en", "Fem": "ei", "Neuter": "et"}

# The concepts table, fetched at most once per dictionary per process. It is
# a reference list that changes on ordbokene's release cycle, not per lookup.
# A failed fetch caches `{}` so one outage does not mean one HTTP attempt per
# placeholder; expansion then degrades to the raw id, which is visible in the
# output rather than fatal to the lookup (OB9).
_CONCEPTS: dict[str, dict] = {}
_CONCEPTS_LOCK = threading.Lock()


def concepts(dict_code: str = "bm") -> dict:
    """`{id: {"class": …, "expansion": …}}` as ordbokene publishes it."""
    with _CONCEPTS_LOCK:
        if dict_code not in _CONCEPTS:
            _CONCEPTS[dict_code] = _fetch_concepts(dict_code)
        return _CONCEPTS[dict_code]


def _fetch_concepts(dict_code: str) -> dict:
    try:
        resp = requests.get(f"{BASE_URL}/{dict_code}/concepts.json", timeout=_TIMEOUT)
        resp.raise_for_status()
        table = resp.json().get("concepts")
    except (requests.RequestException, ValueError):
        return {}
    return table if isinstance(table, dict) else {}


def expand_entity(entity_id: str, dict_code: str = "bm") -> str:
    """An abbreviation's published expansion, or the id itself when the table
    has no row for it or could not be fetched — a visible gap, never a
    guess."""
    row = concepts(dict_code).get(entity_id)
    if isinstance(row, dict) and row.get("expansion"):
        return row["expansion"]
    return entity_id or ""


def collapse(text: str) -> str:
    return " ".join((text or "").split())


# `el` ("eller"): resolved to this sentinel, then joined as `/` with the
# whitespace on both sides removed (`resolve`).
_SLASH = "\x00/"


def _item_text(item: dict, dict_code: str) -> str:
    if item.get("type_") == "relation" and item.get("id") == "el":
        return _SLASH
    if item.get("type_") in ("entity", "relation"):
        return expand_entity(item.get("id"), dict_code)
    if item.get("text"):
        return item["text"]
    # `article_ref` — the referenced lemma ONLY. `hgno` and
    # `definition_order` sit right beside it and are not read (OB2).
    lemmas = item.get("lemmas") or []
    for lemma in lemmas:
        if isinstance(lemma, dict) and lemma.get("lemma"):
            return lemma["lemma"]
        if isinstance(lemma, str) and lemma:
            return lemma
    if not lemmas and item.get("type_") != "article_ref":
        return expand_entity(item.get("id"), dict_code)  # OS6
    return ""


def resolve(content: str, items: list[dict], dict_code: str = "bm") -> str | None:
    """`$` placeholders filled in order from `items[]`. A count mismatch
    returns None — the caller drops the node rather than emitting a literal
    `$`."""
    parts = (content or "").split("$")
    placeholders = len(parts) - 1
    if placeholders == 0:
        return content
    texts = [_item_text(item, dict_code) for item in items or ()]
    if len(texts) != placeholders:
        return None
    resolved = parts[0]
    for text, tail in zip(texts, parts[1:]):
        if text == _SLASH:
            resolved = resolved.rstrip() + "/" + tail.lstrip()
        else:
            resolved += text + tail
    return resolved


def article_pos(article: dict) -> str | None:
    for lemma in article.get("lemmas") or ():
        for paradigm in lemma.get("paradigm_info") or ():
            tags = paradigm.get("tags") or []
            if tags:
                mapped = PARADIGM_POS.get(tags[0]) or canonical_pos(tags[0])
                if mapped:
                    return mapped
    return None


def search(word: str, dict_code: str, include: str | None = None) -> list[int]:
    """The article ids ordbokene returns for `word`. `include` is passed
    through unchanged when given — `/examples` sends `e`, and `/definitions`
    sends nothing because it wants every article and does its own filtering
    (OB6)."""
    params = {"w": word, "dict": dict_code}
    if include:
        params["include"] = include
    try:
        resp = requests.get(f"{BASE_URL}/api/articles", params=params, timeout=_TIMEOUT)
        resp.raise_for_status()
        return resp.json().get("articles", {}).get(dict_code, [])
    except requests.RequestException as exc:
        raise ProviderLookupError(f"ordbokene.no request failed: {exc}") from exc


def article(article_id: int, dict_code: str) -> dict:
    try:
        resp = requests.get(f"{BASE_URL}/{dict_code}/article/{article_id}.json", timeout=_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        raise ProviderLookupError(f"ordbokene.no request failed: {exc}") from exc
