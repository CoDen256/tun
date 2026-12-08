"""
adapters/ordbokene_examples.py — the `ordbokene` `/examples` provider: a
live call against ord.uib.no (`/api/articles?w=…` →
`/{dict}/article/{id}.json`), rebuilt on design O1-O7.

ordbokene resolves inflection itself (`stilte` → both `stille` verbs,
`mannen`/`menn` → `mann`), so no form expansion happens here.

- **O1 — PoS per article** from `lemmas[].paradigm_info[].tags[0]`.
- **O2 — sense**: ALL explanations of the definition the example sits in,
  joined `; `, whitespace collapsed, with `$` placeholders resolved from
  the explanation's own `items[]` — `article_ref` → the linked lemma's
  text ("see that word"), `entity` → its expansion. An explanation that is
  only `$` with nothing resolvable is dropped rather than emitted as `$`,
  which is what the old adapter did.
- **O3 — PoS-switch notes**: an explanation ending in `:` that names a
  part of speech (`brukt som adverb:`) is not sense text — it gives the
  examples of that definition their own `pos`, and they keep the
  enclosing definition's sense.
- **O4 — examples**: `quote.content` with `$` filled in order from
  `quote.items[].text`; a count mismatch skips the example. The items'
  texts are the exact inflected form used, so form matching is read from
  them rather than guessed.
- **O5 — expressions**: each `sub_article`, at any depth, is ONE
  `expression` candidate whose `expression_examples` are its own
  examples — not separate candidates. stabbur uses them to prefill a new
  note for the expression.
- **O6 — order**: every expression first, then examples with an exact-form
  match, then the rest, dictionary order within each.
"""

from __future__ import annotations

from adapters._examples import EXAMPLE, EXPRESSION, finish
from adapters._ordbokene import (
    DICT_FOR_LANG as _DICT_FOR_LANG,
)
from adapters._ordbokene import (
    POS_SWITCH_RE as _POS_SWITCH_RE,
)
from adapters._ordbokene import article as _article
from adapters._ordbokene import article_pos as _article_pos
from adapters._ordbokene import collapse as _collapse
from adapters._ordbokene import resolve as _resolve
from adapters._ordbokene import search as _search
from adapters.kaikki_examples import form_match
from norwegian import parse_query, query_variants
from pos import canonical_pos
from registry import registry


def _examples_of(elements: list[dict]) -> list[tuple[str, list[str]]]:
    """`[(example text, the exact inflected forms it used)]` for the
    `example` elements directly under `elements` (O4)."""
    out = []
    for element in elements or ():
        if element.get("type_") != "example":
            continue
        quote = element.get("quote") or {}
        items = quote.get("items") or []
        resolved = _resolve(quote.get("content", ""), items)
        if resolved is None:
            continue
        forms = [i.get("text") for i in items if i.get("text")]
        out.append((_collapse(resolved), forms))
    return out


def _walk(elements: list[dict], sense: str | None, pos: str | None, out: list[tuple]) -> None:
    """Collects `(example, forms, sense, pos)` from a definition tree."""
    explanations = []
    switch_pos = None
    for element in elements or ():
        if element.get("type_") != "explanation":
            continue
        resolved = _resolve(element.get("content", ""), element.get("items") or [])
        if resolved is None:
            continue
        resolved = _collapse(resolved)
        if not resolved or resolved == "$":
            continue
        match = _POS_SWITCH_RE.match(resolved)
        if match:
            # O3 — a PoS-switch note is not sense text.
            named = canonical_pos(match.group(2).strip())
            if named:
                switch_pos = named
                continue
        explanations.append(resolved.rstrip(":"))

    own_sense = "; ".join(explanations) if explanations else sense
    own_pos = switch_pos or pos

    for example, forms in _examples_of(elements):
        out.append((example, forms, own_sense, own_pos))

    for element in elements or ():
        if element.get("type_") == "definition":
            _walk(element.get("elements") or [], own_sense, own_pos, out)


def _sub_articles(node, found: list[dict]) -> None:
    """Sub-articles at ANY depth (O5). ordbokene files them as inline
    `{type_: "sub_article", lemmas: [...], article: {...}}` elements
    nested inside a definition, not under a top-level key."""
    if isinstance(node, dict):
        if node.get("type_") == "sub_article":
            found.append(node)
            return
        for value in node.values():
            _sub_articles(value, found)
    elif isinstance(node, list):
        for item in node:
            _sub_articles(item, found)


class OrdbokeneExamplesAdapter:
    def lookup(self, input_dict: dict) -> dict:
        query = input_dict["query"]
        dict_code = _DICT_FOR_LANG.get(input_dict.get("lang"), "bm")
        limit = input_dict.get("limit", 3)
        base = parse_query(query).base or query
        wanted_forms = {v.lower() for v in query_variants(base)}

        article_ids = _search(base, dict_code, include="e")

        expressions: list[dict] = []
        matched: list[dict] = []
        other: list[dict] = []
        for article_id in article_ids:
            article = _article(article_id, dict_code)
            pos = _article_pos(article)
            body = article.get("body") or {}

            collected: list[tuple] = []
            for definition in body.get("definitions") or ():
                _walk(definition.get("elements") or [], None, pos, collected)
            for example, forms, sense, example_pos in collected:
                candidate: dict = {"example": example, "type": EXAMPLE}
                if example_pos:
                    candidate["pos"] = [example_pos]
                if sense:
                    candidate["sense"] = sense
                hit = (
                    any(f.lower() in wanted_forms for f in forms)
                    if forms
                    else form_match(example, wanted_forms)
                )
                (matched if hit else other).append(candidate)

            subs: list[dict] = []
            _sub_articles(body, subs)
            for sub in subs:
                expressions.append(self._expression(sub, pos))

        return finish(expressions + matched + other, limit)

    def _expression(self, sub: dict, pos: str | None) -> dict:
        lemmas = sub.get("lemmas") or []
        lemma = ""
        for entry in lemmas:
            lemma = (entry.get("lemma") if isinstance(entry, dict) else entry) or lemma
        body = (sub.get("article") or {}).get("body") or sub.get("body") or {}
        collected: list[tuple] = []
        for definition in body.get("definitions") or ():
            _walk(definition.get("elements") or [], None, pos, collected)
        senses = [sense for _e, _f, sense, _p in collected if sense]
        candidate: dict = {
            "example": lemma or sub.get("lemma") or "",
            "type": EXPRESSION,
            "expression_examples": [example for example, _f, _s, _p in collected],
        }
        if pos:
            candidate["pos"] = [pos]
        if senses:
            candidate["sense"] = "; ".join(dict.fromkeys(senses))
        return candidate


registry.register("examples", "ordbokene", OrdbokeneExamplesAdapter())
