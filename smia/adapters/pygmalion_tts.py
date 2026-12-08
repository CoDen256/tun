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


def _contains_rows(db, key: str):
    """Every row whose `match_key` mentions `key` anywhere (TA7's superset
    half). `LIKE` is only the cheap pre-filter — `contains_words` makes the
    whole-word decision, so `stillas` never answers `stille`."""
    pattern = "%" + key.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    return db.execute(
        select(*_COLUMNS).where(PygmalionAudio.match_key.like(pattern, escape="\\"))
    ).all()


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
            if not rows and wanted:
                rows = _rows(db, PygmalionAudio.match_key, wanted)
            # TA7 is not only a filter: a recording whose transcript
            # CONTAINS the headword is OFFERED, and the rule is written for
            # every /tts provider, not dict.cc's alone. `heter` therefore
            # reaches the stored `Hva heter du?`. The `%…%` scan is over one
            # local table of ~33 k short keys; the whole-word decision is
            # made in Python below, since SQL `LIKE` would also match
            # `stillas` for `stille`.
            supersets = _contains_rows(db, wanted) if wanted else []

        # A subset is never offered: the old tier 3 (retry with trailing
        # particles stripped) answered `stille opp` with two recordings of
        # `stille`, a different word from the one asked for.
        def _key(row):
            return row.match_key or normalize_match_key(row.text or row.word)

        exact = [r for r in rows if _key(r) == wanted]
        extra = [r for r in supersets if _key(r) != wanted and contains_words(_key(r), wanted)]

        # TA2: the fixed dialect order, and every take is kept. Exact
        # matches lead their supersets (TA9's second key), which the route's
        # ordering then confirms.
        def _order(row):
            return (
                DIALECT_ORDER.get(PLACE_DIALECT.get(row.dialect), len(DIALECTS)),
                row.dialect, row.word, row.take,
            )

        exact.sort(key=_order)
        extra.sort(key=_order)
        exact_set = set(exact)
        candidates, seen = [], set()
        for row in exact + extra:
            if row.sha256 in seen:
                continue
            seen.add(row.sha256)
            # TA4: `transcript` is what the recording speaks, always
            # present. TA1: the recording town is `place` and its dialect is
            # `dialect`; `voice` would mean the SPEAKER, which this corpus
            # does not name, so it is omitted.
            candidate = {
                "source": "human",
                "transcript": row.text or row.word,
            }
            # TA8: a superset is LISTED, not handed over — the caller asks
            # again with that transcript to get its bytes. The audio is
            # local here, so nothing was downloaded either way; what the
            # rule buys is one candidate shape across providers.
            if row in exact_set:
                candidate["sha256"] = row.sha256
            else:
                candidate["audio"] = True
            dialect = PLACE_DIALECT.get(row.dialect)
            if dialect:
                candidate["dialect"] = dialect
            if row.dialect:
                candidate["place"] = row.dialect
            candidates.append(candidate)
        return {"candidates": candidates}


registry.register("tts", "pygmalion", PygmalionTtsAdapter(), count=pygmalion_audio_count)
