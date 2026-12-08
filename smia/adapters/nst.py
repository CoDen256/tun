"""
adapters/nst.py — the `nst` /ipa provider: the NST NOFABET lexicon and its
five dialect lexica, one candidate per transcription, each naming the
dialect it belongs to (design P1/P2/P5).

Every candidate is `{ipa, dialect, notation, pos?, source?}`:

- `dialect` is one of the six fixed values; the standard lexicon (plus
  `newwords_2022.csv` and the `.pron` alternatives) is `standard`, and the
  five dialect lexica map onto `east`/`southwest`/`west`/`central`/`north`.
- `pos` is the row's own part of speech, mapped onto the canonical
  vocabulary. It is what makes a homograph orderable: `lyse`, `tømmer` and
  `kokken` have a different toneme as a noun than as a verb, and the
  caller's `pos` hint picks between them.
- `source` is `main` / `newwords` / `alt`, which P2 orders in that order:
  a main pronunciation before an alternative one.

**Written registers are dropped at import** (P1): NB's "written" lexicon
means "reading bokmål aloud in that region", which differs from standard in
3.7–5.2% of rows in the east/central/north and mostly in un-retroflexed r
elsewhere — variants NST's own alternative pronunciations already carry.
"""

from __future__ import annotations

from sqlalchemy import text

from db.session import session_scope
from ipa_dialects import NST_AREA_DIALECT
from ipa_notation import normalise
from pos import canonical_pos
from registry import registry

# NST's own part-of-speech tags (P5.1).
_NST_POS = {
    "NN": "substantiv",
    "VB": "verb",
    "JJ": "adjektiv",
    "AB": "adverb",
    "PP": "preposisjon",
    "KN": "konjunksjon",
    "SBU": "subjunksjon",
    "PN": "pronomen",
    "DT": "determinativ",
    "IE": None,  # the infinitive marker `å`: not a part of speech of its own
    "UO": "interjeksjon",
    "RG": "tallord",
    "PM": "egennavn",
}


def _pos_list(raw: str | None) -> list[str]:
    """NST packs a subcategory into the tag for proper names —
    `PM|person|SUR`, `PM|place|GEO`, `PM|group|COM`, `PM||UNS`. Keying on the
    whole string missed every one of them, so ~58 000 rows silently lost
    their part of speech; the leading field is the part of speech and the
    subcategory is discarded (`ipa-afterfixes` PA7)."""
    head = (raw or "").split("|")[0].strip().upper()
    value = _NST_POS.get(head, canonical_pos(raw))
    return [value] if value else []


class NstAdapter:
    def lookup(self, input_dict: dict) -> dict:
        word = input_dict["query"]
        candidates: list[dict] = []
        with session_scope() as db:
            standard_rows = db.execute(
                text(
                    "SELECT ipa, pos, source FROM nst_lexicon WHERE wordform = :word"
                ),
                {"word": word},
            ).all()
            for ipa, row_pos, source in standard_rows:
                candidate = {
                    "ipa": normalise(ipa),
                    "dialect": "standard",
                    "notation": "phonemic",
                }
                pos_values = _pos_list(row_pos)
                if pos_values:
                    candidate["pos"] = pos_values
                if source and source != "main":
                    candidate["source"] = source
                candidates.append(candidate)

            # Spoken registers only (P1): the written half is dropped.
            dialect_rows = db.execute(
                text(
                    "SELECT dialect_area, ipa, pos FROM nst_dialect "
                    "WHERE wordform = :word AND register = 'spoken'"
                ),
                {"word": word},
            ).all()
            for area, ipa, row_pos in dialect_rows:
                dialect = NST_AREA_DIALECT.get(area)
                if dialect is None:
                    continue
                candidate = {
                    "ipa": normalise(ipa),
                    "dialect": dialect,
                    "notation": "phonemic",
                }
                pos_values = _pos_list(row_pos)
                if pos_values:
                    candidate["pos"] = pos_values
                candidates.append(candidate)

        return {"candidates": [c for c in candidates if c["ipa"]]}


def _nst_count(db) -> int:
    return db.execute(text("SELECT count(*) FROM nst_lexicon")).scalar()


registry.register("ipa", "nst", NstAdapter(), count=_nst_count)
