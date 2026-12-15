"""
adapters/dictcc_static.py — the `dictcc_static` /definitions and
/expressions provider: lookups against the local import of dict.cc's
NO-EN/NO-DE/DE-EN dumps. No network call, no inflections, no audio
(D-DC5) — the dataset is `term1, term2, pos, tags` only.

No client library applies here at all (`provider-client-policy`) — this
isn't even a network call, just a lookup against a local import of a
dataset dict.cc doesn't publish any client for in the first place.

`senses-and-expressions` SE14: `lang: "nb"` only (the dump also holds DE-EN,
deliberately unused), and BOTH Norwegian pairs are read — NO-EN fills
`definition.en`, NO-DE fills `definition.de`. Candidate building is the
shared code in `adapters/_dictcc_terms.py` (ST1: the same code as
`dictcc_api`, only the row source differs).
"""

from __future__ import annotations

from sqlalchemy import text

from adapters._dictcc_terms import (
    Row,
    build_definition_candidates,
    build_expression_candidates,
)
from db.session import session_scope
from norwegian import lookup_variants, parse_query
from registry import registry
from senses import require_nb

# (pair, target language) — Norwegian is `term1` of both dumps.
_NB_PAIRS = (("no_en", "en"), ("no_de", "de"))


def _rows(sql: str, params: dict) -> list:
    out = []
    with session_scope() as db:
        for pair, lang in _NB_PAIRS:
            for source, target, pos, tags in db.execute(text(sql), {**params, "pair": pair}).all():
                out.append((lang, Row(
                    source=source, target=target, entry_type=pos, order=len(out), tags=tags,
                )))
    return out


def _like_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class DictccStaticAdapter:
    """`/definitions`. ST2: the dump carries no usage score, so dump order
    (`id`) alone ranks the rows. ST3: the word-class column maps via the
    canonical vocabulary, and an `adj adv` row counts for BOTH an adjektiv
    and an adverb candidate. ST4: the subject-tag column is a plain label
    on the item (SE2), never part of `definition` and never a merge key.
    """

    def lookup(self, input_dict: dict) -> dict:
        require_nb("dictcc_static", input_dict)
        query = input_dict["query"]
        variants = lookup_variants(query)
        # DA1: a complement entry (`å banne over noen/noe`) is a sense of
        # the headword, so terms that START with the headword are read too;
        # `complement_of` decides in Python which of them qualify.
        prefixes = [_like_escape(v) + " %" for v in variants]
        rows = _rows(
            """
            SELECT term1, term2, pos, tags FROM dictcc_static_entry
            WHERE pair = :pair
              AND (term1_clean = ANY(:variants) OR term1_clean ILIKE ANY(:prefixes))
            ORDER BY id
            """,
            {"variants": variants, "prefixes": prefixes},
        )
        return {"candidates": build_definition_candidates(rows, parse_query(query).base)}


class DictccStaticExpressionsAdapter:
    """`/expressions` (SE15): the dump's multi-word entries containing the
    headword as whole words. Never sets `audio` — the dump has no
    recordings. Whole-word containment is decided in Python; the SQL only
    narrows to terms that mention the word at all."""

    def lookup(self, input_dict: dict) -> dict:
        require_nb("dictcc_static", input_dict)
        base = parse_query(input_dict["query"]).base or input_dict["query"]
        pattern = "%" + _like_escape(base) + "%"
        rows = _rows(
            """
            SELECT term1, term2, pos, tags FROM dictcc_static_entry
            WHERE pair = :pair AND term1_clean ILIKE :pattern AND term1_clean LIKE '% %'
            ORDER BY id
            """,
            {"pattern": pattern},
        )
        return {"candidates": build_expression_candidates(rows, base)}


def _dictcc_static_count(db) -> int:
    return db.execute(text("SELECT count(*) FROM dictcc_static_entry")).scalar()


registry.register("definitions", "dictcc_static", DictccStaticAdapter(), count=_dictcc_static_count)
registry.register(
    "expressions", "dictcc_static", DictccStaticExpressionsAdapter(), count=_dictcc_static_count
)
