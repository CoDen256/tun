"""
adapters/lexin_translate.py — the `lexin` /translations provider: a live call
against LEXIN's findwords API (lexin-provider design D4/D5/D6, rebuilt on
provider-contract-unify LX1–LX4).

ONE pair: `nb→nb`, LEXIN's plain-Norwegian definition of each entry, one
candidate per definition carrying `pos` and (for nouns) `gender` as an
article. `context` carries the entry's register note (`uformelt`) and
nothing else — the headword is no longer repeated there, because a
candidate can no longer BE another headword: fuzzy hits are dropped (LX2).

Two rules were reversed here, deliberately:
- `nb→en` is gone (LX1). LEXIN's "engelsk" dictionary is a separate
  English monolingual dictionary searched by the query string, not a
  translation of the Norwegian entry — `fyr` returns `FYI`, `lys` returns
  `dark`/`gloomy`. Nothing links the two, so the pair was answering with
  unrelated words.
- Fuzzy matches ARE filtered now (LX2), reversing "entries LEXIN returns
  because they merely contain the query SHALL NOT be filtered out".
"""

from __future__ import annotations

from adapters._dictcc_terms import normalise_phrase
from norwegian import parse_query
from ordering import make_groups_contiguous
from pos import canonical_pos
from registry import registry

from ._lexin import UnsupportedPairError, entry_gender, find

# LX1: the `nb→en` pair is REMOVED. LEXIN's "engelsk" dictionary is not a
# translation of the Norwegian one — it is an English monolingual
# dictionary searched by the query string (`fyr` → `FYI`, `lys` →
# `dark/gloomy`), and no request flag links the two. `lexin` answers
# `/translations` for `nb→nb` only; any other pair is the ordinary
# unsupported-pair error.
_PAIRS = {("nb", "nb"): "bokmål"}


def _dedupe(candidates: list[dict]) -> list[dict]:
    seen, out = set(), []
    for candidate in candidates:
        key = (candidate["text"], candidate.get("context"), tuple(candidate.get("pos") or ()))
        if key not in seen:
            seen.add(key)
            out.append(candidate)
    return out


class LexinTranslateAdapter:
    def lookup(self, input_dict: dict) -> dict:
        pair = (input_dict["lang_from"], input_dict["lang_to"])
        select_lang = _PAIRS.get(pair)
        if select_lang is None:
            raise UnsupportedPairError(f"lexin does not support the {pair} pair")

        query = input_dict["query"]
        # The article (and `å`) is a HINT, never part of what is searched
        # for: smia "reads and strips it itself" (D2b/T2). LEXIN's search
        # is literal, so passing `et fyr` through made the provider itself
        # answer with one entry instead of three, and `ei bok` with none —
        # the hint FILTERED, which X3 forbids ("orders, never filters").
        base = parse_query(query).base or query
        wanted = normalise_phrase(base)
        entries = find(base, select_lang)

        candidates: list[dict] = []
        for entry in entries:
            # LX2 — exact headword only. LEXIN's search is fuzzy: it returns
            # every entry whose definition merely mentions the query
            # (`fyr` → `brann`, `fyrstikk`, `ildsfarlig`). Those are not
            # senses of the queried word.
            if normalise_phrase(entry.headword) != wanted:
                continue
            pos = canonical_pos(entry.pos)
            gender = entry_gender(entry) if pos == "substantiv" else None
            for definition in entry.definitions:
                candidate: dict = {"text": definition}
                if pos:
                    candidate["pos"] = [pos]
                if gender:
                    candidate["gender"] = [gender]  # a list of articles (D2b/X3)
                if entry.register:
                    candidate["context"] = entry.register
                candidates.append(candidate)

        # LX4 — (pos, gender) groups contiguous, in LEXIN's own order.
        return {"candidates": make_groups_contiguous(_dedupe(candidates))}


registry.register("translations", "lexin", LexinTranslateAdapter())
