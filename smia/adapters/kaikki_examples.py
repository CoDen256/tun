"""
adapters/kaikki_examples.py — the `kaikki` `/examples` provider, rebuilt on
design K1-K5 against the derived `kaikki_example` table.

**Two sources, own list first** (K1):

- *own list* — the examples filed under the entries of the queried word's
  lemma(s), the query resolved through Ordbank so `menn` and `mannen` reach
  `mann`'s examples. Before this change the lookup was an exact headword
  match, so `mannen` returned `[]`.
- *full text* — every kaikki example text, searched with the same Ordbank
  form expansion the corpus providers use. A full-text hit carries **no**
  `pos` (it is an example of some other word that happens to use this one).
  An example found by both is kept once, as an own-list hit.

**Ranking** (K2) — "form match" means the example contains the exact
queried surface form, word-boundary and case-insensitive:

  own-list form-match · own-list other form · full-text form-match ·
  full-text other form · then every quotation, in the same order among
  themselves.

The `pos` hint is applied afterwards, outside the cached payload
(`ordering.order_examples_payload`), so the same candidates come back with
or without it.

The source repairs (K3) and the English-text heuristic (K4) run at import
— see `scripts/import_kaikki_examples.py`.
"""

from __future__ import annotations

import re

from sqlalchemy import text as sa_text

from adapters._examples import EXAMPLE, QUOTATION, finish, join_translations
from adapters._form_expansion import surface_forms, to_tsquery_or
from db.session import session_scope
from norwegian import parse_query, query_variants
from pos import canonical_pos
from registry import registry

_FETCH_CAP = 500


def form_match(example: str, forms: set[str]) -> bool:
    lowered = example.lower()
    for form in forms:
        if not form:
            continue
        if re.search(rf"(?<!\w){re.escape(form.lower())}(?!\w)", lowered):
            return True
    return False


class KaikkiExamplesAdapter:
    def lookup(self, input_dict: dict) -> dict:
        query = input_dict["query"]
        limit = input_dict.get("limit", 3)
        base = parse_query(query).base or query
        wanted_forms = {v.lower() for v in query_variants(base)}

        with session_scope() as db:
            lemma_forms = surface_forms(db, base)
            own = db.execute(
                sa_text(
                    """
                    SELECT word, pos, example, translation, sense, kind
                    FROM kaikki_example WHERE word = ANY(:forms) LIMIT :cap
                    """
                ),
                {"forms": lemma_forms, "cap": _FETCH_CAP},
            ).all()
            full_text = db.execute(
                sa_text(
                    """
                    SELECT word, pos, example, translation, sense, kind
                    FROM kaikki_example
                    WHERE tsv @@ to_tsquery('simple', :tsquery)
                    LIMIT :cap
                    """
                ),
                {"tsquery": to_tsquery_or(lemma_forms), "cap": _FETCH_CAP},
            ).all()

        seen: set[str] = set()
        tiers: dict[int, list[dict]] = {t: [] for t in range(1, 6)}
        for rows, own_list in ((own, True), (full_text, False)):
            for word, raw_pos, example, translation, sense, kind in rows:
                if example in seen:
                    continue
                seen.add(example)
                candidate: dict = {"example": example}
                candidate["type"] = QUOTATION if kind == "quotation" else EXAMPLE
                if own_list:
                    pos = canonical_pos(raw_pos)
                    if pos:
                        candidate["pos"] = [pos]
                translations = join_translations([translation])
                if translations:
                    candidate["translations"] = {"en": translations}
                if sense:
                    candidate["sense"] = sense
                if kind == "quotation":
                    tier = 5
                elif own_list:
                    tier = 1 if form_match(example, wanted_forms) else 2
                else:
                    tier = 3 if form_match(example, wanted_forms) else 4
                tiers[tier].append(candidate)

        ordered = [c for tier in range(1, 6) for c in tiers[tier]]
        return finish(ordered, limit)


def _kaikki_examples_count(db) -> int:
    return db.execute(sa_text("SELECT count(*) FROM kaikki_example")).scalar()


registry.register("examples", "kaikki", KaikkiExamplesAdapter(), count=_kaikki_examples_count)
