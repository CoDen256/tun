"""
adapters/lexin_definitions.py — the `lexin` /definitions provider: a live
call against LEXIN's findwords API (lexin-provider design D4/D5/D6, rebuilt
on provider-contract-unify LX1–LX4, moved off `/translations` by
`definitions-split` DF1).

ONE pair: `nb→nb`, LEXIN's plain-Norwegian definition of each entry, one
candidate per definition. LEXIN is the only provider of this kind that
returns a definition in the lexicographic sense; for dict.cc and google a
`definition` is a target-language equivalent (DF2's recorded limitation).

Three rules were reversed here, deliberately:
- `nb→en` is gone (LX1). LEXIN's "engelsk" dictionary is a separate
  English monolingual dictionary searched by the query string, not a
  translation of the Norwegian entry — `fyr` returns `FYI`, `lys` returns
  `dark`/`gloomy`. Nothing links the two, so the pair was answering with
  unrelated words.
- Fuzzy matches ARE filtered now (LX2), reversing "entries LEXIN returns
  because they merely contain the query SHALL NOT be filtered out".
- A parenthesised group in LEXIN's own oppslagsord is removed before the
  comparison (DF7), so `å stille opp` reaches `stille opp (for)`. The
  `entry` field keeps the parentheses — that is what LEXIN actually
  records. No other partial match is introduced: `stille` still does not
  match `stille opp`, and `stille opp noen` still does not match
  `stille opp`.
"""

from __future__ import annotations

import re

from norwegian import parse_query, provider_headword
from ordering import make_definition_blocks_contiguous
from pos import canonical_pos
from registry import registry

from ._lexin import UnsupportedPairError, entry_gender, find

# LEXIN's `kom` field is not always a register note. Alongside `uformelt`
# it carries polysemy/homograph indices (`pol-2`, `hom-1`) — a bookkeeping
# key for which reading of the headword an entry is, meaningless to a
# reader. They went unnoticed inside the old `context`; DF5 puts the note
# in front of the operator, so they are dropped here (builder's call, the
# same judgment the dict.cc label list takes: a misclassification costs a
# label's position, never a candidate).
_INDEX_NOTE_RE = re.compile(r"^(pol|hom)-\d+$")


# LX1: the `nb→en` pair is REMOVED (see the module docstring). `lexin`
# answers `/definitions` for `nb→nb` only; any other pair is the ordinary
# unsupported-pair error.
_PAIRS = {("nb", "nb"): "bokmål"}


def _dedupe(candidates: list[dict]) -> list[dict]:
    seen, out = set(), []
    for candidate in candidates:
        key = (
            candidate["entry"],
            candidate["definition"],
            candidate.get("pos"),
            tuple(candidate.get("senses") or ()),
        )
        if key not in seen:
            seen.add(key)
            out.append(candidate)
    return out


class LexinDefinitionsAdapter:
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
        wanted = provider_headword(base)
        entries = find(base, select_lang)

        candidates: list[dict] = []
        for entry in entries:
            # LX2 — exact headword only, with DF7's parentheses removed from
            # LEXIN's side first. LEXIN's search is fuzzy: it returns every
            # entry whose definition merely mentions the query (`fyr` →
            # `brann`, `fyrstikk`, `ildsfarlig`). Those are not senses of
            # the queried word.
            if provider_headword(entry.headword) != wanted:
                continue
            pos = canonical_pos(entry.pos)
            article = entry_gender(entry) if pos == "substantiv" else None
            # DF3/DF5: no `gender` and no `context` field — the article is
            # the `{…}` of a `senses` member and the register note
            # (`uformelt`) is a label in the same bracket.
            note = entry.register if not _INDEX_NOTE_RE.match(entry.register or "") else ""
            bracket = f"[{note}]" if note else ""
            brace = f"{{{article}}}" if article else ""
            member = " ".join(part for part in (bracket, brace) if part)
            for definition in entry.definitions:
                candidate: dict = {
                    # `entry` is the oppslagsord AS WRITTEN, parentheses
                    # included: it is what makes the DF7 match auditable.
                    "entry": entry.headword,
                    "definition": definition,
                }
                if pos:
                    candidate["pos"] = pos  # a SCALAR on this kind (DF3)
                if member:
                    candidate["senses"] = [member]
                candidates.append(candidate)

        # DF9 — `pos` blocks contiguous, in LEXIN's own order.
        return {"candidates": make_definition_blocks_contiguous(_dedupe(candidates))}


registry.register("definitions", "lexin", LexinDefinitionsAdapter())
