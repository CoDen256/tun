"""
adapters/lexin_examples.py — the `lexin` `/examples` provider, rebuilt on
design L1-L5.

- **L1 — entry filter**, reversing the examples-api rule "entries LEXIN
  returns because they merely contain the query SHALL NOT be filtered
  out". An entry contributes only when its headword (`~` removed,
  parenthesised parts dropped) equals the query, or the query is one of
  its `mor` forms. The phrasal verbs and compounds LEXIN returns for
  `stille` — `stille opp`, `stille inn`, `stille ut`, `fram~stille` — are
  therefore dropped, and found when queried themselves. The operator:
  "stille opp is a different verb".
- **L2 — PoS** from `kat` (`verb_no_partisipp` → verb).
- **L3 — examples**: each `eks` is an `example` candidate whose `sense` is
  the entry's definition.
- **L4 — idioms**: each `idi` is an `expression` candidate; the text is
  what precedes the FINAL balanced parenthesised group and that group's
  content is the sense (`ti stille! (vær stille!)` → `Ti stille!` /
  `vær stille!`). LEXIN has no examples per idiom, so no
  `expression_examples`.
- **L5 — order**: expressions first, then examples, exact queried form
  before other forms.
"""

from __future__ import annotations

from adapters._dictcc_terms import normalise_phrase
from adapters._examples import EXAMPLE, EXPRESSION, finish
from adapters.kaikki_examples import form_match
from norwegian import parse_query, query_variants
from pos import canonical_pos
from registry import registry

from ._lexin import find, inflected_forms


def split_idiom(text: str) -> tuple[str, str | None]:
    """`(expression, sense)` — the text before the final balanced
    parenthesised group, and that group's content (L4).

    `stille seg (tvilende) (være (tvilende))` → `stille seg (tvilende)` /
    `være (tvilende)`: only the LAST group is the meaning, and it may
    itself contain parentheses.
    """
    stripped = text.rstrip()
    if not stripped.endswith(")"):
        return text.strip(), None
    depth = 0
    for index in range(len(stripped) - 1, -1, -1):
        char = stripped[index]
        if char == ")":
            depth += 1
        elif char == "(":
            depth -= 1
            if depth == 0:
                expression = stripped[:index].strip()
                sense = stripped[index + 1 : -1].strip()
                if expression and sense:
                    return expression, sense
                return text.strip(), None
    return text.strip(), None


class LexinExamplesAdapter:
    def lookup(self, input_dict: dict) -> dict:
        if input_dict.get("lang", "nb") != "nb":
            return {"candidates": []}
        query = input_dict["query"]
        limit = input_dict.get("limit", 3)
        base = parse_query(query).base or query
        wanted = normalise_phrase(base)
        wanted_forms = {v.lower() for v in query_variants(base)}

        expressions: list[dict] = []
        matched: list[dict] = []
        other: list[dict] = []
        seen: set[tuple] = set()

        # The base form, never the caller's text: a leading article or `å`
        # is a hint smia strips itself (D2b), and LEXIN's search is literal
        # — `ei bok` searched verbatim answers about `lese` and `side`.
        for entry in find(base, "bokmål"):
            # L1 — the entry must BE the queried word, not merely mention it.
            if normalise_phrase(entry.headword) != wanted and base.casefold() not in inflected_forms(entry):
                continue
            pos = canonical_pos(entry.pos)
            sense = "; ".join(entry.definitions) or None

            for idiom in entry.idioms:
                expression, idiom_sense = split_idiom(idiom)
                key = (EXPRESSION, expression)
                if not expression or key in seen:
                    continue
                seen.add(key)
                candidate: dict = {"example": expression, "type": EXPRESSION}
                if pos:
                    candidate["pos"] = [pos]
                if idiom_sense:
                    candidate["sense"] = idiom_sense
                expressions.append(candidate)

            for example in entry.examples:
                key = (EXAMPLE, example)
                if key in seen:
                    continue
                seen.add(key)
                candidate = {"example": example, "type": EXAMPLE}
                if pos:
                    candidate["pos"] = [pos]
                if sense:
                    candidate["sense"] = sense
                (matched if form_match(example, wanted_forms) else other).append(candidate)

        return finish(expressions + matched + other, limit)


registry.register("examples", "lexin", LexinExamplesAdapter())
