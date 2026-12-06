"""
adapters/tatoeba.py — the `tatoeba` `/examples` provider: a corpus lookup
against the imported Tatoeba Norwegian Bokmål export, rebuilt on design
T1-T5.

- **T1 — translation**: `translations.en` is every linked English version
  of the sentence, joined `/` in link order. Tatoeba publishes the links
  and the English sentences for the same ids; 14,353 of the 18,898
  Norwegian sentences (75%) have one.
- **T2 — type**: a sentence tagged `idiom` or `proverb` is an
  `expression` (with no `sense` — Tatoeba gives none); everything else is
  a `sentence`.
- **T3 — every other tag is ignored**, `@needs native check` included:
  the operator asked for it to be treated like any other sentence.
- **T4 — no PoS**: the corpus has none, so the hint has no effect here.
- **T5 — order**: expressions first; within each type the exact queried
  form before other Ordbank forms; within that, the existing corpus
  length/quality ranking (in its `prefer_short` form — every Tatoeba line
  is a complete sentence, so the spec's "strongly preferring short ones"
  holds all the way down; the symmetric curve put `Du har rett.` 54th of
  89 for `rett`) and its stable hash tie-break.

Query shape is otherwise identical to `adapters/leipzig.py`'s — the two
differ only in which `corpus` values they filter to.
"""

from __future__ import annotations

from sqlalchemy import text

from adapters._examples import EXPRESSION, SENTENCE, finish, join_translations
from adapters._form_expansion import surface_forms, to_tsquery_or
from adapters._ranking import PRE_RANK_FETCH_CAP, rank_rows
from db.session import session_scope
from norwegian import parse_query, query_variants
from registry import registry

_EXPRESSION_TAGS = {"idiom", "proverb"}


class TatoebaAdapter:
    def lookup(self, input_dict: dict) -> dict:
        query = input_dict["query"]
        limit = input_dict.get("limit", 3)
        base = parse_query(query).base or query
        exact_forms = {v.lower() for v in query_variants(base)}

        with session_scope() as db:
            forms = surface_forms(db, base)
            rows = db.execute(
                text(
                    """
                    SELECT id, corpus, text, word_count, translation, tags
                    FROM corpus_sentence
                    WHERE corpus = 'tatoeba'
                      AND tsv @@ to_tsquery('simple', :tsquery)
                    ORDER BY md5(id::text || :word)
                    LIMIT :cap
                    """
                ),
                {"tsquery": to_tsquery_or(forms), "word": base, "cap": PRE_RANK_FETCH_CAP},
            ).all()

        expressions: list[dict] = []
        sentences: list[dict] = []
        # `prefer_short`: every Tatoeba line is a hand-written complete
        # sentence, so the spec's "strongly preferring short ones" applies
        # without the fragment risk the scraped corpora have (T5/T01).
        for row in rank_rows(rows, base, exact_forms, prefer_short=True):
            _id, corpus, sentence, _wc, translation, tags = row
            tag_values = {t.strip() for t in (tags or "").split(",") if t.strip()}
            candidate: dict = {
                "example": sentence,
                "type": EXPRESSION if tag_values & _EXPRESSION_TAGS else SENTENCE,
                "source": corpus,
            }
            joined = join_translations([translation] if translation else [])
            if joined:
                candidate["translations"] = {"en": joined}
            (expressions if candidate["type"] == EXPRESSION else sentences).append(candidate)

        return finish(expressions + sentences, limit)


def _tatoeba_count(db) -> int:
    return db.execute(text("SELECT count(*) FROM corpus_sentence WHERE corpus = 'tatoeba'")).scalar()


registry.register("examples", "tatoeba", TatoebaAdapter(), count=_tatoeba_count)
