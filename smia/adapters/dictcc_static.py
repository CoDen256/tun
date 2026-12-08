"""
adapters/dictcc_static.py — the `dictcc_static` /definitions provider: a
direct lemma-pair lookup against the local import of dict.cc's NO-EN/
NO-DE/DE-EN dumps (task 2.2). No network call, no inflections, no audio
(D-DC5) — the dataset is `term1, term2, pos, tags` only.

No client library applies here at all (`provider-client-policy`) — this
isn't even a network call, just a lookup against a local import of a
dataset dict.cc doesn't publish any client for in the first place.

Returns every matching row for the lemma pair, grouped by `(pos, tags)`
(`translate-multi-candidate` D-TM1/D-TM2) — rows sharing the same
pos/tags are the same sense, joined into one candidate's `text` with `/`;
different pos/tags become separate candidates. Previously took only the
first matching row (`ORDER BY id LIMIT 1`), discarding every other sense
the dataset actually has for this lemma pair.
"""

from __future__ import annotations

from sqlalchemy import text

from cache import ProviderLookupError
from cache import UnsupportedPairError as _UnsupportedPairError
from db.session import session_scope
from adapters._dictcc_terms import Row, build_definition_candidates
from norwegian import parse_query, query_variants
from registry import registry

# {(from, to): (pair, query_clean_column, answer_column)} — the query
# matches against the *_clean column (grammar annotations like "{n}"
# stripped, see db/models.py's DictccStaticEntry docstring) but the
# answer returned is the raw, annotated column.
_PAIRS = {
    ("nb", "en"): ("no_en", "term1_clean", "term2"),
    ("en", "nb"): ("no_en", "term2_clean", "term1"),
    ("nb", "de"): ("no_de", "term1_clean", "term2"),
    ("de", "nb"): ("no_de", "term2_clean", "term1"),
    ("de", "en"): ("de_en", "term1_clean", "term2"),
    ("en", "de"): ("de_en", "term2_clean", "term1"),
}


# One class for every provider, defined in cache.py: an unsupported pair
# is a 4xx caller error, not a provider failure (acceptance 23).
UnsupportedPairError = _UnsupportedPairError


class DictccStaticAdapter:
    """ST1: the same term parsing, exact-headword filter, `(pos,
    definition)` merge, register list and contiguous `pos` blocks as
    `dictcc_api` — through the SAME code (`adapters/_dictcc_terms.py`).
    Only the row source differs.

    ST2: the dump carries no usage score, so dump order (`id`) alone ranks
    the rows. ST3: the word-class column maps via the canonical vocabulary,
    and an `adj adv` row counts for BOTH an adjektiv and an adverb
    candidate. ST4: the subject-tag column is a label inside the candidate's
    `senses` bracket (`definitions-split` DF5), never part of `definition`
    and never part of a merge key.
    """

    def lookup(self, input_dict: dict) -> dict:
        from_lang, to_lang = input_dict["lang_from"], input_dict["lang_to"]
        mapping = _PAIRS.get((from_lang, to_lang))
        if mapping is None:
            raise UnsupportedPairError(f"dictcc_static does not support the ({from_lang}, {to_lang}) pair")
        pair, query_col, answer_col = mapping
        source_col = "term1" if answer_col == "term2" else "term2"

        # Query preparation only applies when Norwegian is the queried
        # (`from`) side — a non-`nb` word is used exactly as given.
        query = input_dict["query"]
        variants = query_variants(query) if from_lang == "nb" else [query]
        query_base = parse_query(query).base if from_lang == "nb" else query

        with session_scope() as db:
            rows = db.execute(
                text(
                    f"""
                    SELECT {source_col}, {answer_col}, pos, tags FROM dictcc_static_entry
                    WHERE pair = :pair AND {query_col} = ANY(:variants)
                    ORDER BY id
                    """
                ),
                {"pair": pair, "variants": variants},
            ).all()

        parsed = [
            Row(source=source, target=answer, entry_type=pos, order=index, tags=tags)
            for index, (source, answer, pos, tags) in enumerate(rows)
        ]
        return {"candidates": build_definition_candidates(parsed, query_base)}


def _dictcc_static_count(db) -> int:
    return db.execute(text("SELECT count(*) FROM dictcc_static_entry")).scalar()


registry.register("definitions", "dictcc_static", DictccStaticAdapter(), count=_dictcc_static_count)
