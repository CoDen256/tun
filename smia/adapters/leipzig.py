"""
adapters/leipzig.py — the `leipzig` `/examples` provider: ONE provider
spanning its three constituent corpora (`web_2020`, `news_2013`,
`wikipedia_2014`), per examples-api design D2 — the same "one provider,
several varieties tagged per-candidate" pattern `adapters/nst.py` uses
for its dialect areas. A single lookup queries all three in one SQL
statement and ranks across them together.

Rebuilt on design Z1-Z4:

- **Z1 — sentences** are `type: sentence` with `source` = the corpus
  name, no `pos` and no translation. Inflections match through Ordbank
  expansion, and the EXACT queried form is ranked first, other
  inflections after.
- **Z2 — new rejection rules** live in `adapters/_ranking.is_junk`:
  `Foto:`/`Illustrasjon:` captions, bylines, `Kopier lenkeadresse`,
  leading date stamps and site boilerplate, none of which the existing
  two-sentence check caught.
- **Z3 — collocations as expressions**: Leipzig's `co_n` pairs are
  adjacent words with a significance score. A pair survives when one side
  is any Ordbank form of the query and the partner is a content word —
  `stille opp`, `stille seg`, `stille krav` survive; `å stille`,
  `har krav`, `krav .` do not. Each kept pair is one `expression`
  candidate whose `expression_examples` are up to three corpus sentences
  containing that exact pair. At most five per lookup, the exact queried
  form first, then by significance.
- **Z4 — order**: expressions, then sentences.
"""

from __future__ import annotations

from sqlalchemy import text

from adapters._examples import EXPRESSION, SENTENCE, finish
from adapters._form_expansion import surface_forms, to_tsquery_or
from adapters._ranking import PRE_RANK_FETCH_CAP, rank_rows
from db.session import session_scope
from norwegian import parse_query, query_variants
from registry import registry

_CORPORA = ("web_2020", "news_2013", "wikipedia_2014")

# Z3's partner filter: a pair is only an expression when the OTHER word
# carries meaning. Particles, prepositions, `seg` and content words stay;
# the function words below do not.
_PARTNER_STOPWORDS = frozenset(
    "å og at som en et ei den det de denne dette disse jeg du han hun vi "
    "dere er var har ble blir være blitt hadde "
    # Modals, for the same reason as the auxiliaries: `kan stille` is not
    # an expression, it is a tense.
    "kan skal vil må bør kunne skulle ville måtte burde".split()
)

MAX_EXPRESSIONS = 5
MAX_EXPRESSION_EXAMPLES = 3


class LeipzigAdapter:
    def lookup(self, input_dict: dict) -> dict:
        query = input_dict["query"]
        limit = input_dict.get("limit", 3)
        base = parse_query(query).base or query
        exact_forms = {v.lower() for v in query_variants(base)}

        with session_scope() as db:
            forms = surface_forms(db, base)
            tsquery = to_tsquery_or(forms)

            rows = db.execute(
                text(
                    """
                    SELECT id, corpus, text, word_count
                    FROM corpus_sentence
                    WHERE corpus = ANY(:corpora)
                      AND tsv @@ to_tsquery('simple', :tsquery)
                    ORDER BY md5(id::text || :word)
                    LIMIT :cap
                    """
                ),
                {"tsquery": tsquery, "word": base, "cap": PRE_RANK_FETCH_CAP,
                 "corpora": list(_CORPORA)},
            ).all()

            ranked = rank_rows(rows, base, exact_forms)
            expressions = self._collocations(db, forms, exact_forms, ranked)

        sentences = [
            {"example": row[2], "type": SENTENCE, "source": row[1]} for row in ranked
        ]
        return finish(expressions + sentences, limit)

    def _collocations(self, db, forms, exact_forms, ranked_rows) -> list[dict]:
        lowered = [f.lower() for f in forms]
        pairs = db.execute(
            text(
                """
                SELECT word_a, word_b, significance
                FROM corpus_collocation
                WHERE word_a = ANY(:forms) OR word_b = ANY(:forms)
                ORDER BY significance DESC
                LIMIT 200
                """
            ),
            {"forms": lowered},
        ).all()

        seen: set[str] = set()
        scored: list[tuple] = []
        for word_a, word_b, significance in pairs:
            if word_a in lowered:
                own, partner = word_a, word_b
            else:
                own, partner = word_b, word_a
            if partner in _PARTNER_STOPWORDS or partner in lowered:
                continue
            phrase = f"{word_a} {word_b}"
            if phrase in seen:
                continue
            seen.add(phrase)
            scored.append((own not in exact_forms, -float(significance), phrase))

        scored.sort()
        out = []
        for _exact, _significance, phrase in scored[:MAX_EXPRESSIONS]:
            examples = [
                row[2] for row in ranked_rows
                if phrase in row[2].lower()
            ][:MAX_EXPRESSION_EXAMPLES]
            out.append({
                "example": phrase,
                "type": EXPRESSION,
                "expression_examples": examples,
            })
        return out


def _leipzig_count(db) -> int:
    return db.execute(
        text("SELECT count(*) FROM corpus_sentence WHERE corpus = ANY(:corpora)"),
        {"corpora": list(_CORPORA)},
    ).scalar()


registry.register("examples", "leipzig", LeipzigAdapter(), count=_leipzig_count)
