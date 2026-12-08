"""
adapters/ordbokene_definitions.py — the `ordbokene` /definitions provider: a
live call against ord.uib.no, built on design OB1-OB10.

The second true `nb→nb` source after `lexin`. For `dictcc` and `google` a
`definition` is a target-language equivalent (`definitions-split` DF2's
recorded limitation); ordbokene, like LEXIN, returns a Norwegian explanation
of the word.

The article JSON `/examples` already walks carries both. What that adapter
harvests is the `example` nodes; the `explanation` nodes it walks past are
the definitions. Everything shared lives in `adapters/_ordbokene.py`.

- **OB1 — one `bruk`, one candidate.** A `definition` node with at least one
  explanation of its own is a candidate; one with none is recursed into. That
  single rule covers all three article shapes ordbokene uses: the wrapper
  form (`stille` the verb, whose three numbered senses sit under one empty
  parent), the flat form (`fyr¹`, explanations directly under the body) and
  the nested `sub_definition` form (`stille` the adjective).
- **OB2 — the text** is the node's explanations joined `; `. A cross-
  reference resolves to the referenced **lemma alone**: `hgno` and
  `definition_order`, which ordbokene's own page renders as the
  `stanse (2II, 2)` decorations, are never read.
- **OB3 — a cross-reference IS a definition.** `/examples` drops an
  explanation that is a bare `$`; here it resolves, and what it resolves to
  is the answer — without it `fyr` loses its whole "fire" reading.
- **OB4 — labels.** An explanation's leading `… :` prefix is a label, split
  AFTER placeholder resolution. The two-source rule the spec was written
  with collapsed into this one: every `domain`/`rhetoric` abbreviation
  observed live (19 of them, `i fysikk`, `i overført betydning`,
  `i matematikk`, `musikk`, …) is already colon-terminated, so routing on
  the concepts `class` would have added a branch that never fires. The class
  table still supplies the expansion — see `_ordbokene.expand_entity`.
- **OB5 — the article** comes off the paradigm's gender tag, and the
  homograph index is dropped (LEXIN's `hom-N` precedent).
- **OB6/OB7 — exact headword**, and no sub-articles: `ta fyr` is a superset
  of `fyr`, which DF6 forbids on this kind. Both stay on `/examples`.

Nothing in `ordering.py` changes: a scalar `pos` plus an `{article}` inside
`senses` is all `order_definitions_payload` needs (OB8).
"""

from __future__ import annotations

from cache import UnsupportedPairError
from norwegian import parse_query, provider_headword
from ordering import make_definition_blocks_contiguous
from pos import canonical_pos
from registry import registry

from adapters._ordbokene import (
    PARADIGM_GENDER,
    POS_SWITCH_RE,
    article,
    article_pos,
    collapse,
    resolve,
    search,
)

# OB6: `nb→nb` only. ordbokene's nynorsk dictionary is reachable
# (`dict=nn`) and deliberately out of scope — this provider introduces no
# `nn` pair to any kind.
_PAIRS = {("nb", "nb"): "bm"}


def _split_label(text: str) -> tuple[str | None, str]:
    """`"i medisin: svikt i evnen til …"` → `("i medisin", "svikt i evnen
    til …")` (OB4).

    Split on the FIRST colon only, and only when both sides are non-empty: an
    explanation that is nothing but a note (`brukt som adverb:`) must yield no
    definition text at all, so it is returned as the empty string and dropped
    by the caller.

    Measured over 373 explanations across 25 words, all 34 colons found were
    label prefixes. An explanation whose definition text legitimately contains
    a colon would lose its head to the bracket; no such case was observed, and
    a length guard was rejected as a threshold with no evidence behind it. The
    cost of a misread is a label's position, never a candidate — the same
    tier-2 judgment `definitions-split` DF5 took for dict.cc's labels.
    """
    if ":" not in text:
        return None, text
    head, tail = text.split(":", 1)
    head, tail = head.strip(), tail.strip()
    if head and tail:
        return head, tail
    return None, tail


def _node_text(elements: list[dict], dict_code: str) -> tuple[list[str], list[str]]:
    """`(definition parts, labels)` from the explanations directly under
    `elements` — this node's own, never a child's."""
    parts: list[str] = []
    labels: list[str] = []
    for element in elements or ():
        if element.get("type_") != "explanation":
            continue
        resolved = resolve(element.get("content", ""), element.get("items") or [], dict_code)
        if resolved is None:
            # OB2 — a placeholder/item count mismatch drops this explanation,
            # not the node. A node left with nothing yields no candidate,
            # which is OB1 applied to what survived.
            continue
        resolved = collapse(resolved)
        if not resolved or resolved == "$":
            continue
        match = POS_SWITCH_RE.match(resolved)
        if match and canonical_pos(match.group(2).strip()):
            # A PoS-switch note is not sense text (`/examples` O3). Stripping
            # it here is what makes the `brukt som adverb:` sub-definitions
            # self-eliminate rather than needing a special case.
            continue
        label, text = _split_label(resolved)
        if label:
            labels.append(label)
        if text:
            parts.append(text)
    return parts, labels


def _walk(elements: list[dict], out: list[tuple[list[str], list[str]]], dict_code: str) -> None:
    """Collects `(definition parts, labels)` per OB1, in document order.

    Only `definition` elements are descended into, which is also what keeps
    `sub_article` nodes out (OB7): their own `article.body.definitions` are
    never reached, so `ta fyr` cannot become a candidate of `fyr`.
    """
    for element in elements or ():
        if element.get("type_") != "definition":
            continue
        own = element.get("elements") or []
        parts, labels = _node_text(own, dict_code)
        if parts:
            out.append((parts, labels))
        _walk(own, out, dict_code)


def _matching_lemma(article_body: dict, wanted: str) -> dict | None:
    """The article's own lemma, when it IS the queried headword (OB6).

    ordbokene resolves inflection server-side, so a search for `fyr` also
    returns the article for `fyre` and a search for `stille` the one for
    `still`. Those are different words; the `lexin` LX2/DF7 rule drops them.
    Every homograph of the matching lemma survives — `fyr¹`, `fyr²` and
    `fyr³` are all literally `fyr`.
    """
    for lemma in article_body.get("lemmas") or ():
        if not isinstance(lemma, dict):
            continue
        if provider_headword(lemma.get("lemma") or "") == wanted:
            return lemma
    return None


def _article_of(lemma: dict) -> str | None:
    """The `{article}` of a `senses` member, from the lemma's own paradigm
    gender tags (OB5). `bok` carries a `Fem` and a `Masc` paradigm, which is
    `{en/ei}` — one member, not two."""
    genders = {
        tag
        for paradigm in lemma.get("paradigm_info") or ()
        for tag in (paradigm.get("tags") or [])
        if tag in PARADIGM_GENDER
    }
    if genders == {"Masc", "Fem"}:
        return "en/ei"
    if len(genders) == 1:
        return PARADIGM_GENDER[next(iter(genders))]
    # Defensive: any other combination is outside the article vocabulary
    # `definitions-split` DF5 fixed (`en`, `ei`, `et`, `en/ei`), so the first
    # by that vocabulary's own order is written rather than an invented
    # string. None was observed live.
    for tag in ("Masc", "Fem", "Neuter"):
        if tag in genders:
            return PARADIGM_GENDER[tag]
    return None


def _senses_member(labels: list[str], article_str: str | None) -> str | None:
    bracket = ""
    if labels:
        bracket = f"[{' / '.join(dict.fromkeys(labels))}]"
    brace = f"{{{article_str}}}" if article_str else ""
    member = " ".join(part for part in (bracket, brace) if part)
    return member or None


def _dedupe(candidates: list[dict]) -> list[dict]:
    seen, out = set(), []
    for candidate in candidates:
        key = (
            candidate["entry"],
            candidate["definition"],
            candidate.get("pos"),
            tuple(candidate.get("senses") or ()),
        )
        if key not in seen:
            seen.add(key)
            out.append(candidate)
    return out


class OrdbokeneDefinitionsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        pair = (input_dict["lang_from"], input_dict["lang_to"])
        dict_code = _PAIRS.get(pair)
        if dict_code is None:
            raise UnsupportedPairError(f"ordbokene does not support the {pair} pair")

        query = input_dict["query"]
        # The article (and `å`) is a HINT, never part of what is searched
        # for — smia reads and strips it itself, and the stripped article is
        # what orders the candidates afterwards.
        base = parse_query(query).base or query
        wanted = provider_headword(base)

        candidates: list[dict] = []
        for article_id in search(base, dict_code):
            body = article(article_id, dict_code)
            lemma = _matching_lemma(body, wanted)
            if lemma is None:
                continue
            pos = article_pos(body)
            article_str = _article_of(lemma) if pos == "substantiv" else None

            collected: list[tuple[list[str], list[str]]] = []
            _walk((body.get("body") or {}).get("definitions") or [], collected, dict_code)
            for parts, labels in collected:
                candidate: dict = {
                    # The lemma AS WRITTEN. The homograph index sits beside it
                    # in `hgno` and is dropped — bookkeeping that tells a
                    # reader nothing, exactly as `lexin` drops `hom-N`.
                    "entry": lemma.get("lemma") or base,
                    "definition": "; ".join(parts),
                }
                if pos:
                    candidate["pos"] = pos  # a SCALAR on this kind (DF3)
                member = _senses_member(labels, article_str)
                if member:
                    candidate["senses"] = [member]
                candidates.append(candidate)

        # DF9 — `pos` blocks contiguous, in ordbokene's own article and
        # definition order within each block.
        return {"candidates": make_definition_blocks_contiguous(_dedupe(candidates))}


registry.register("definitions", "ordbokene", OrdbokeneDefinitionsAdapter())
