"""
adapters/ordbokene_definitions.py — the `ordbokene` /definitions and
/expressions providers: live calls against ord.uib.no, built on
`ordbokene-definitions` OB1-OB10 and regrouped by `senses-and-expressions`
SE7/SE8.

`lang: "nb"` only, filling `definition.nb`. The article JSON is walked once
per article; everything shared lives in `adapters/_ordbokene.py`.

## /definitions (SE7)

- **OB1 — one node, one item.** A `definition` node with at least one
  explanation of its own is an item; one with none is recursed into. That
  covers the wrapper form (`stille` the verb), the flat form (`fyr¹`) and the
  nested `sub_definition` form (`stille` the adjective).
- **The item's `definition.nb`** is the node's explanations split into a list
  on top-level `,`/`;` (OB2: a cross-reference resolves to the referenced
  lemma alone; OB3: a cross-reference IS a definition; `sense-synonym-lists`
  SY3: never a joined string). Its **`labels`** are the leading `… :`
  prefixes (OB4), and its **`examples`** are the `example` nodes directly
  under it, placeholders filled from the quote's own items.
- **"Used as another PoS"** (`brukt som adverb:`, and since
  `dictionary-adapter-fixes` DA2 every other spelling: `brukt som adverb`,
  `…;`, `…: i høy grad`, `brukt som adv: …`, `brukt som gradsadverb: …`):
  the sub-node's examples form an item in the candidate of the named PoS.
  Its definition is the note's own text when it has any (`i høy grad`),
  otherwise the ENCLOSING node's. So `uten bråk og uro; lydløs` appears in
  the `adjektiv` candidate with its own examples and in an `adverb`
  candidate with the adverbial ones. The note text appears in no field.
- **"Se: …"** is navigation, not a meaning, and is dropped on both kinds
  (DA1.7; it used to leak into `/definitions` as a label `Se`).
- **Homographs** with the same lemma, PoS and gender merge into one
  candidate (SE2), article order kept. `gender` comes off the paradigm tags
  (OB5), on nouns only.
- **Exact headword** (OB6) and **no sub-articles** (OB7) — those are
  `/expressions`'.

## /expressions (SE8)

The `sub_article` nodes, at any depth, of the queried word's OWN articles —
exactly what ordbokene.no prints on that word's page, and no extra request:
an expression filed under another headword (`stille sitt lys under en
skjeppe`, under *lys*) is not looked for. One candidate per sub-article
lemma (a `[a|b]` slot written `a/b`), no `pos` (the article's PoS often does
not match: `gå stille i dørene` is filed under the adjective), one item per
definition node by the same rule as above. A "Se: …" explanation is
dropped; an item left with nothing is not emitted. Every
sub-article is returned — `/examples` used to cap them at 10, which is how
most of `ta`'s were never seen.
"""

from __future__ import annotations

import re

from norwegian import parse_query, provider_headword
from ordering import make_definition_blocks_contiguous
from registry import registry
from senses import Groups, make_item, require_nb, split_values

from adapters._ordbokene import (
    PARADIGM_GENDER,
    article,
    article_pos,
    collapse,
    resolve,
    search,
    switch_pos,
)

_DICT_CODE = "bm"  # OB6: the nynorsk dictionary is never reached

_SEE_RE = re.compile(r"^se\s*:", re.IGNORECASE)
_SLOT_RE = re.compile(r"\[([^\]]*)\]")


def _split_label(text: str) -> tuple[str | None, str]:
    """`"i medisin: svikt i evnen til …"` → `("i medisin", "svikt i evnen
    til …")` (OB4).

    Split on the FIRST colon only, and only when both sides are non-empty.
    Measured over 373 explanations across 25 words, all 34 colons found were
    label prefixes; the cost of a misread is a label's position, never an
    item."""
    if ":" not in text:
        return None, text
    head, tail = text.split(":", 1)
    head, tail = head.strip(), tail.strip()
    if head and tail:
        return head, tail
    return None, tail


def _node_text(elements) -> tuple[list[str], list[str], str | None]:
    """`(definition parts, labels, switch pos)` from the explanations
    directly under a node — this node's own, never a child's. `switch pos`
    is the PoS a `brukt som …` note names, when the node has one; the
    note's own text, if any, is one of the parts (DA2.2)."""
    parts: list[str] = []
    labels: list[str] = []
    switch = None
    for element in elements or ():
        if element.get("type_") != "explanation":
            continue
        resolved = resolve(element.get("content", ""), element.get("items") or [], _DICT_CODE)
        if resolved is None:
            continue  # OB2 — a count mismatch drops the explanation
        resolved = collapse(resolved)
        if not resolved or resolved == "$":
            continue
        pos, own = switch_pos(resolved)
        if pos is not None:
            switch = pos
            if not own:
                continue
            resolved = own
        if _SEE_RE.match(resolved):
            continue  # SE8, DA1.7: "Se: …" is navigation, not a meaning
        label, text = _split_label(resolved)
        if label:
            labels.append(label)
        if text:
            parts.append(text)
    return parts, labels, switch


def _examples(elements) -> list[str]:
    """The `example` nodes directly under a node, placeholders filled in
    order from the quote's own items; a count mismatch skips the example."""
    out = []
    for element in elements or ():
        if element.get("type_") != "example":
            continue
        quote = element.get("quote") or {}
        resolved = resolve(quote.get("content", ""), quote.get("items") or [], _DICT_CODE)
        if resolved is None:
            continue
        resolved = collapse(resolved)
        if resolved:
            out.append(resolved)
    return out


def walk(elements, out: list, *, enclosing=None) -> None:
    """Collects `(switch pos or None, item)` in document order (OB1, SE7).

    `enclosing` is the nearest ancestor's `(parts, labels)`, which a
    PoS-switch sub-node with no text of its own borrows as its definition.
    A switch note WITH text of its own (`brukt som adverb: i høy grad`) is
    that text's item, in the named PoS (DA2.2)."""
    for element in elements or ():
        if element.get("type_") != "definition":
            continue
        own = element.get("elements") or []
        parts, labels, switch = _node_text(own)
        examples = _examples(own)
        if parts:
            item = make_item({"nb": split_values(parts)}, labels=labels, examples=examples)
            if item is not None:
                out.append((switch, item))
            walk(own, out, enclosing=(parts, labels))
        elif switch:
            if enclosing is not None and examples:
                item = make_item(
                    {"nb": split_values(enclosing[0])}, labels=enclosing[1], examples=examples
                )
                if item is not None:
                    out.append((switch, item))
            walk(own, out, enclosing=enclosing)
        else:
            if examples:
                item = make_item(None, examples=examples)
                if item is not None:
                    out.append((None, item))
            walk(own, out, enclosing=enclosing)


def _matching_lemma(article_body: dict, wanted: str) -> dict | None:
    """The article's own lemma, when it IS the queried headword (OB6).
    ordbokene resolves inflection server-side, so a search for `fyr` also
    returns `fyre`; those are different words and are dropped. Every
    homograph of the matching lemma survives."""
    for lemma in article_body.get("lemmas") or ():
        if not isinstance(lemma, dict):
            continue
        if provider_headword(lemma.get("lemma") or "") == wanted:
            return lemma
    return None


def _article_of(lemma: dict) -> str | None:
    """The candidate's `gender`, from the lemma's own paradigm gender tags
    (OB5). `bok` carries a `Fem` and a `Masc` paradigm: `en/ei`."""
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
    for tag in ("Masc", "Fem", "Neuter"):
        if tag in genders:
            return PARADIGM_GENDER[tag]
    return None


def _own_articles(query: str):
    """`(base, [(article body, matching lemma)])` for the queried word."""
    base = parse_query(query).base or query
    wanted = provider_headword(base)
    found = []
    for article_id in search(base, _DICT_CODE):
        body = article(article_id, _DICT_CODE)
        lemma = _matching_lemma(body, wanted)
        if lemma is not None:
            found.append((body, lemma))
    return base, found


def _sub_articles(node, found: list) -> None:
    """Sub-articles at ANY depth. ordbokene files them as inline
    `{type_: "sub_article", lemmas: [...], article: {...}}` elements nested
    inside a definition, not under a top-level key."""
    if isinstance(node, dict):
        if node.get("type_") == "sub_article":
            found.append(node)
            return
        for value in node.values():
            _sub_articles(value, found)
    elif isinstance(node, list):
        for item in node:
            _sub_articles(item, found)


def expression_text(lemma: str) -> str:
    """`stille klokka etter [noe|noen]` → `stille klokka etter noe/noen`."""
    return collapse(_SLOT_RE.sub(lambda m: m.group(1).replace("|", "/"), lemma or ""))


def article_variants(body: dict, matched: dict) -> list[str]:
    """QF4: the article's OTHER lemmas — its spelling variants (`lyve`,
    `juge`, `ljuge`, `lyge` are one article; so are `skåre`, `score`), in
    ordbokene's order, without a leading `å`, deduplicated. Only the same
    article counts: `vedlegge` merely links to the separate `legge ved`."""
    own = provider_headword(matched.get("lemma") or "")
    out: list[str] = []
    for lemma in body.get("lemmas") or ():
        text = lemma.get("lemma") if isinstance(lemma, dict) else lemma
        text = " ".join((text or "").split())
        if text.casefold().startswith("å "):
            text = text[2:].strip()
        if not text or provider_headword(text) == own or text in out:
            continue
        out.append(text)
    return out


def _with_variants(candidate: dict, variants: list[str]) -> dict:
    """`variants` on the candidate, omitted entirely when there are none
    (QF4.1). Key order is re-imposed by `canonical_definition_candidate`."""
    if variants:
        candidate["variants"] = variants
    return candidate


class OrdbokeneDefinitionsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        require_nb("ordbokene", input_dict)
        base, articles = _own_articles(input_dict["query"])

        groups = Groups("entry")
        # Re-homed items (a `brukt som <pos>:` node, SE7) are added only
        # AFTER every article's native items: a candidate lists its own
        # senses first, in article order, then what other articles lend it.
        # Otherwise the verb `stille`'s `brukt som adjektiv:` node
        # (`hun er godt stilt`) would lead the adjektiv candidate, because
        # the verb article comes first.
        rehomed: list = []
        # QF4: `(entry, pos, gender)` -> the spelling variants of the
        # article(s) that candidate came from. Data only: never changes
        # matching, ordering or which candidates are returned (QF4.4).
        variants: dict[tuple, list[str]] = {}

        def note_variants(key: tuple, found: list[str]) -> None:
            bucket = variants.setdefault(key, [])
            bucket.extend(v for v in found if v not in bucket)

        for body, lemma in articles:
            pos = article_pos(body)
            entry = lemma.get("lemma") or base
            gender = _article_of(lemma) if pos == "substantiv" else None
            own_variants = article_variants(body, lemma)
            note_variants((entry, pos, gender), own_variants)
            collected: list = []
            walk((body.get("body") or {}).get("definitions") or [], collected)
            for switch, item in collected:
                if switch and switch != pos:
                    rehomed.append((entry, switch, item, own_variants))
                else:
                    groups.add(entry, pos, gender, item)
        for entry, switch, item, own_variants in rehomed:
            groups.add(entry, switch, None, item)
            note_variants((entry, switch, None), own_variants)

        candidates = [
            _with_variants(c, variants.get((c["entry"], c.get("pos"), c.get("gender"))) or [])
            for c in groups.candidates()
        ]
        # DF9 — `pos` blocks contiguous, article and definition order kept.
        return {"candidates": make_definition_blocks_contiguous(candidates)}


class OrdbokeneExpressionsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        require_nb("ordbokene", input_dict)
        _base, articles = _own_articles(input_dict["query"])

        groups = Groups("expression")
        for body, _lemma in articles:
            subs: list = []
            _sub_articles(body.get("body") or {}, subs)
            for sub in subs:
                lemma = ""
                for entry in sub.get("lemmas") or []:
                    lemma = (entry.get("lemma") if isinstance(entry, dict) else entry) or lemma
                expression = expression_text(lemma)
                if not expression:
                    continue
                sub_body = (sub.get("article") or {}).get("body") or sub.get("body") or {}
                collected: list = []
                walk(sub_body.get("definitions") or [], collected)
                groups.ensure(expression)
                for _switch, item in collected:
                    groups.add(expression, None, None, item)

        return {"candidates": groups.candidates(keep_bare=True)}


registry.register("definitions", "ordbokene", OrdbokeneDefinitionsAdapter())
registry.register("expressions", "ordbokene", OrdbokeneExpressionsAdapter())
