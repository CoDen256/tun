"""
adapters/kaikki_ipa.py — the `kaikki` /ipa provider: `kaikki_entry.sounds[]`
from the same dump the `/inflections`, `/tts` and `/examples` kaikki
adapters read (D-S4), shaped into the unified `/ipa` candidate (design P6).

What changed with smia-provider-unification:

- the entry's `pos` is carried (P6.1) — `vatnet` is noun `'ʋatnə` and verb
  `"ʋatnə`, `laget` is verb `lɑːɡət` and noun `lɑːɡə`, and the caller's
  hint is what tells them apart;
- tone is converted to the one notation (P6.2): a `¹`/`²` digit in a
  phonemic form and a grave/circumflex on the stressed vowel in a phonetic
  one both become `¹`/`²` (`ipa-afterfixes` PA1 retired the ASCII `'`/`"`),
  and every tone diacritic is then removed;
- a phonetic and a phonemic form that NORMALISE to the same string merge
  into one candidate, as `phonetic` (P6.3) — `[ˈʋàtnə̌]` and `/¹ʋatnə/`
  are one pronunciation written twice;
- place tags become the dialect plus a `place` field, `unstressed` marks
  the reduced form the phrase assembler uses, and the rest of the tags and
  kaikki's free-text `note` are dropped (P6.5);
- `character`/`symbol`/`letter` entries, phoneme and letter-name sounds,
  and strings with unbalanced delimiters are dropped entirely (P6.6).

Optional segments (`(ə)`, `(d)`) are kept as written (P6.4).
"""

from __future__ import annotations

from sqlalchemy import text

from adapters.kaikki import kaikki_entry_count
from db.session import session_scope
from ipa_dialects import dialect_for_tags
from ipa_notation import is_balanced, looks_empty, normalise, strip_delimiters
from pos import canonical_pos
from registry import registry

# Entries that are not words (P6.6).
_DROPPED_POS = {"character", "symbol", "letter"}

# A sound item describing a phoneme or a letter name rather than the word.
_DROPPED_TAGS = {"phoneme", "letter-name", "letter"}


class KaikkiIpaAdapter:
    def lookup(self, input_dict: dict) -> dict:
        word = input_dict["query"]
        with session_scope() as db:
            rows = db.execute(
                text("SELECT pos, sounds FROM kaikki_entry WHERE word = :word"),
                {"word": word},
            ).all()

        # One candidate per normalised string per dialect; a phonetic and a
        # phonemic form that normalise alike merge, and the merged
        # candidate is phonetic (P6.3). `pos` lists union (P2).
        merged: dict[tuple[str, str, str | None], dict] = {}
        order: list[tuple[str, str, str | None]] = []

        for entry_pos, sounds in rows:
            if (entry_pos or "").strip().lower() in _DROPPED_POS:
                continue
            pos_value = canonical_pos(entry_pos)
            for sound in sounds or ():
                raw = sound.get("ipa")
                if not raw or not is_balanced(raw):
                    continue
                tags = sound.get("tags") or []
                if any(tag in _DROPPED_TAGS for tag in tags):
                    continue
                _bare, notation = strip_delimiters(raw)
                ipa = normalise(raw)
                if looks_empty(ipa):
                    continue
                dialect, place = dialect_for_tags(tags)
                key = (ipa, dialect, place)
                candidate = merged.get(key)
                if candidate is None:
                    candidate = merged[key] = {
                        "ipa": ipa,
                        "dialect": dialect,
                        "notation": notation or "phonemic",
                    }
                    if place:
                        candidate["place"] = place
                    if "unstressed" in tags:
                        candidate["unstressed"] = True
                    order.append(key)
                if notation == "phonetic":
                    candidate["notation"] = "phonetic"
                if pos_value:
                    pos_list = candidate.setdefault("pos", [])
                    if pos_value not in pos_list:
                        pos_list.append(pos_value)

        return {"candidates": [merged[key] for key in order]}


registry.register("ipa", "kaikki", KaikkiIpaAdapter(), count=kaikki_entry_count)
