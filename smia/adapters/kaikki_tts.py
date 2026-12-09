"""
adapters/kaikki_tts.py — the `kaikki` /tts provider: the real recordings
referenced by `kaikki_entry.sounds[].mp3_url` (D-S4, the same imported
table the /inflections, /ipa, /definitions and /expressions kaikki adapters read).

Rebuilt on design KT1-KT4:

- **One candidate per distinct `mp3_url`** (KT1), deduplicated BEFORE
  anything is fetched. kaikki stores the *same* `sounds` array on every
  PoS row of a word — `hus` noun + verb, `lys` adj + adv — and the old
  adapter had no deduplication at all, so it downloaded and returned one
  recording several times. Measured in the dev database: 2,630 sound
  items with an `mp3_url` across 2,345 words, but only 2,205 distinct
  urls.
- **No `pos` and no `gender`** (KT2): a kaikki recording is word-level by
  construction, so a `pos` list here would always be "every PoS this word
  has", which says nothing. The hints are inert for this provider.
- `source: "human"` on every candidate (X4); `voice` is the dialect from
  the sound item's `tags` when present, else the speaker name parsed out
  of an `LL-…` filename, else absent (KT3). A boilerplate filename
  (`NB - Pronunciation of Norwegian Bokmål «abort».ogg`, `nb-abort.ogg`)
  yields neither `voice` nor `transcript` — it says nothing a candidate row
  should repeat.
- Matching is the X1 base form, **case-insensitively** (KT4; the old
  lookup was exact and case-sensitive). No form resolution: `husene`
  finds no recording rather than playing `hus`.
"""

from __future__ import annotations

import re
from urllib.parse import unquote

import requests
from sqlalchemy import text

from adapters.kaikki import kaikki_entry_count
from audio_cache import store
from cache import ProviderLookupError
from db.session import session_scope
from norwegian import parse_query
from registry import registry

# Wikimedia Commons (where kaikki.org's mp3_urls point) rejects requests
# with no User-Agent or a generic one — discovered as a live 403.
_HEADERS = {"User-Agent": "smia/0.1 (linguistics service; Tun ecosystem)"}

# `LL-Q9043 (nor)-Jorunn-hus.wav.mp3` — Lingua Libre's own filename
# convention, the one place a kaikki recording names its speaker.
_LL_RE = re.compile(r"LL-[^-]+ \([^)]*\)-([^-]+)-")

# Tags that are not a dialect name.
_NON_DIALECT_TAGS = {"dialectal", "phoneme", "letter-name", "letter"}


def _voice_for(sound: dict, mp3_url: str) -> str | None:
    for tag in sound.get("tags") or ():
        if tag not in _NON_DIALECT_TAGS:
            return tag
    match = _LL_RE.search(unquote(mp3_url.rsplit("/", 1)[-1]))
    return match.group(1) if match else None


class KaikkiTtsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        if input_dict.get("lang", "nb") != "nb":
            return {"candidates": []}
        base = parse_query(input_dict["query"]).base
        if not base:
            return {"candidates": []}

        with session_scope() as db:
            rows = db.execute(
                text("SELECT word, sounds FROM kaikki_entry WHERE lower(word) = lower(:word)"),
                {"word": base},
            ).all()

            # KT1: dedupe across the word's PoS rows BEFORE fetching. The
            # STORED word travels with the sound: TA4's `transcript` is what
            # the recording speaks, which is kaikki's own spelling of the
            # entry — not the query's casing, which would make `Akt` and
            # `akt` answer differently.
            by_url: dict[str, tuple[str, dict]] = {}
            for word, sounds in rows:
                for sound in sounds or ():
                    mp3_url = sound.get("mp3_url")
                    if mp3_url and mp3_url not in by_url:
                        by_url[mp3_url] = (word, sound)

            candidates = []
            for mp3_url, (word, sound) in by_url.items():
                try:
                    resp = requests.get(mp3_url, timeout=10, headers=_HEADERS)
                    resp.raise_for_status()
                except requests.RequestException as exc:
                    raise ProviderLookupError(f"failed to fetch {mp3_url}: {exc}") from exc
                # TA4: `transcript` is what the recording speaks. kaikki's
                # recordings are word-level by construction, so it is the
                # matched entry's own word.
                candidate = {
                    "sha256": store(db, resp.content, "audio/mpeg"),
                    "source": "human",
                    "transcript": word,
                }
                voice = _voice_for(sound, mp3_url)
                if voice:
                    candidate["voice"] = voice
                candidates.append(candidate)

        return {"candidates": candidates}


registry.register("tts", "kaikki", KaikkiTtsAdapter(), count=kaikki_entry_count)
