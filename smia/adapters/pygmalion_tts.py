"""
adapters/pygmalion_tts.py — the `pygmalion` /tts provider: real human
recordings of ~180 Norwegian words in seven dialect areas, from NTNU's
Pygmalion / LearnNoW pronunciation course, imported once from the committed
corpus (`scripts/import_pygmalion.py`) into `pygmalion_audio` + the audio cache.

Candidate shape (`tts-afterfixes` TA1/TA4): `{sha256, source, transcript,
dialect, place}`. `transcript` is what the recording speaks, always present.
The recording town is `place` and the dialect it maps to is `dialect`, from
the SAME table `/ipa` uses — `voice` means the SPEAKER, which this corpus
does not name, so it is omitted. One candidate per recording, never a pick
(CLAUDE.md: candidates, not one answer), and every take is kept, in the fixed
dialect order (TA2).

Coverage is tiny and mostly minimal-pair words, so a miss is the normal
outcome: `{"candidates": []}`, not an error. Matching:

  1. exact: the casefolded, trimmed text equals the stored word;
  2. `normalize_match_key(text)` equals the stored `match_key` (articles, `å`,
     ` + ` compounds, case and punctuation are ignored on both sides) — so
     `avis` finds `ei avis`, which is an EXACT match under TA7, not a subset;
  3. whichever rows those produce are then filtered by **containment**
     (TA7): a transcript containing the query's headword survives, a subset
     of it never does.

The old tier 3 — retry with trailing particles stripped — is **gone**: it
answered `stille opp` with two recordings of `stille`, a different word from
the one asked for. No inflection — that is `/inflect`'s job.
"""

from __future__ import annotations

from sqlalchemy import func, select

from db.models import PygmalionAudio
from db.session import session_scope
from ipa_dialects import DIALECT_ORDER, DIALECTS, PLACE_DIALECT
from norwegian import contains_words, normalize_match_key, parse_query
from registry import registry

def pygmalion_audio_count(db) -> int:
    """Live recording count for `/providers` (provider-catalog spec)."""
    return db.execute(select(func.count()).select_from(PygmalionAudio)).scalar()


_COLUMNS = (
    PygmalionAudio.word, PygmalionAudio.text, PygmalionAudio.dialect,
    PygmalionAudio.take, PygmalionAudio.sha256,
    # TA7 compares in `match_key` space, so the stored key comes along.
    PygmalionAudio.match_key,
)


def _rows(db, column, value):
    return db.execute(select(*_COLUMNS).where(column == value)).all()


class PygmalionTtsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        if input_dict.get("lang", "nb") != "nb":
            return {"candidates": []}
        # X1: the base form, parsed as /inflections parses it.
        text = parse_query(input_dict["query"]).base or input_dict["query"]
        # TA7 is applied in the SAME normalisation the rows are indexed on
        # (`normalize_match_key`): articles, `å`, ` + ` compounds, case and
        # punctuation are ignored on both sides, so `bokhandel` still finds
        # the stored `bok + handel` and `avis` still finds `ei avis` — both
        # EXACT matches under TA7, not subsets.
        wanted = normalize_match_key(text)

        with session_scope() as db:
            rows = _rows(db, PygmalionAudio.word, text.strip().casefold())
            if not rows:
                key = normalize_match_key(text)
                if key:
                    rows = _rows(db, PygmalionAudio.match_key, key)

        # TA7: containment — a recording whose transcript CONTAINS the
        # query's headword is offered, a subset of it never is. Tier 3
        # (particle stripping) is gone: it answered `stille opp` with two
        # recordings of `stille`, a different word from the one asked for.
        rows = [
            r for r in rows
            if contains_words(r.match_key or normalize_match_key(r.text or r.word), wanted)
        ]

        # TA2: the fixed dialect order, and every take is kept.
        rows.sort(key=lambda r: (
            DIALECT_ORDER.get(PLACE_DIALECT.get(r.dialect), len(DIALECTS)),
            r.dialect, r.word, r.take,
        ))
        candidates, seen = [], set()
        for row in rows:
            if row.sha256 in seen:
                continue
            seen.add(row.sha256)
            # TA4: `transcript` is what the recording speaks, always
            # present. TA1: the recording town is `place` and its dialect is
            # `dialect`; `voice` would mean the SPEAKER, which this corpus
            # does not name, so it is omitted.
            candidate = {
                "sha256": row.sha256,
                "source": "human",
                "transcript": row.text or row.word,
            }
            dialect = PLACE_DIALECT.get(row.dialect)
            if dialect:
                candidate["dialect"] = dialect
            if row.dialect:
                candidate["place"] = row.dialect
            candidates.append(candidate)
        return {"candidates": candidates}


registry.register("tts", "pygmalion", PygmalionTtsAdapter(), count=pygmalion_audio_count)
