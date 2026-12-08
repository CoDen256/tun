## Why

`provider-contract-unify` unified `/tts`. Its own operator review (batch
`shadow-smia-pronunciation`, package *smia afterfixes /tts*, 2026-12-08)
found what the response still gets wrong **before** stabbur builds on it.
Every finding was reproduced against the dev stack.

- **Two `/tts` providers can never return audio.** `forvo` and `filmot`
  answer `{"candidates": [], "url": …}` — always empty, plus a top-level
  `url` no other provider emits. Neither has a free API and that is
  permanent (D-T3). They are the biggest reason `/tts` providers are all
  shaped differently.
- **`/tts` has no `dialect`, and pygmalion is pure dialect data.** The town
  is stuffed into `voice`, so `/tts` cannot be filtered or ordered by dialect
  while `/ipa` can — though all eight pygmalion places are already in
  `ipa_dialects.KAIKKI_PLACE_TAGS`. dict.cc names a contributor but no
  dialect, and there is nowhere to record one.
- **Supersets are invisible.** DT1 returns only exact-headword recordings, so
  the ~9 dict.cc expressions containing `stille` that have audio are never
  offered.
- **Subsets are returned.** pygmalion's tier-3 match answers `stille opp`
  with two recordings of **`stille`** — a different word.
- **`context` means two different things**, and dict.cc's register labels are
  parked in it.
- **The text's PoS signal is ignored.** `å stille` returns the *adjective*
  first, where `/inflections` (IF2) and `/ipa` both read `å` as *verb*.
- **`lemma` is silently accepted** (200), where `/ipa` rejects it (PA8).

Already fixed by `provider-contract-unify` and verified live — **no work
here**: the `rett` adverb/adjective bug, the multiple `å rense` candidates,
and dict.cc's slowness.

stabbur's `stabbur-tts-audio` hasn't been built, so the contract can still
change cheaply.

## What Changes

- **NEW capability `/links`.** `POST /links {query, lang}` returns **every**
  link provider at once (`forvo`, `filmot`) as `{provider, url}`. It is the
  one kind that takes **no `provider`** — a named exception, because it
  returns places to look rather than an answer to choose between. `forvo` and
  `filmot` are **removed from `/tts`**, which now means exactly "audio bytes
  exist".
- **NEW** a candidate carries `dialect` and `place`, reusing `/ipa`'s
  vocabulary and table. `voice` means the **speaker** again.
- **NEW** a `speaker_dialect` table keyed `(provider, speaker)`, plus a page
  on `/smia/` to assign one, so dict.cc contributors get dialects at the
  operator's own pace. Unassigned → no `dialect` key.
- **BREAKING** candidates come back in the fixed dialect order; every take is
  kept.
- **BREAKING** `context` → **`transcript`**: the text the recording speaks,
  always present, one meaning for every provider.
- **BREAKING** `sense` → **`senses`**, a list of dict.cc's own notation
  written `[sense] {article}` (`fyr` → `["[mann] {en}", "{et}", …]`).
  The gender mark is mapped to the **article vocabulary**, so D2b holds and
  no response spells gender `m`/`f`/`n`. Register labels are dropped;
  identical entries collapse.
- **BREAKING** `/tts` carries **no `gender` field** — it is derivable from
  `senses` and `transcript`. smia still derives it internally for ordering.
- **BREAKING** matching becomes **containment**: a recording whose transcript
  contains the query's headword is offered; a **subset** never is. Headword
  equality ignores `å` and a leading article and does **not** ignore
  particles. This **reverses DT1** and **removes pygmalion's tier-3** match.
- **NEW** a superset match is **listed, not downloaded**: `transcript`,
  `senses`, `audio: true`, no `sha256`.
- **NEW** candidate order is `pos` → headword → gender.
- The request reads the text's own PoS signal; `lemma` is rejected with 400.

## Capabilities

### Added Capabilities
- `links-api`: the `/links` kind and its providers.

### Modified Capabilities
- `tts-api`: dialect/place, speaker assignment, transcript, senses,
  containment matching, superset listing, ordering, hint reading, rejected
  field, provider set.
- `candidate-contract`: `/tts`'s dialect fields, its gender exception, and
  the audio-less candidate.

## Impact

- smia: `adapters/pygmalion_tts.py` (dialect/place, gender from the article,
  tier-3 removal), `adapters/dictcc_api.py` (containment, superset listing,
  `senses`), `adapters/kaikki_tts.py` (transcript), `adapters/manual_link.py`
  (re-registered under `/links`), `adapters/_dictcc_terms.py` (the `senses`
  rendering), `app.py` (the `/links` route, `/tts` hint reading, `lemma`
  guard, ordering), `ipa_dialects.py` (the place table becomes shared),
  `registry.py` (`KINDS` gains `links`), a new `speaker_dialect` table and
  migration, a new `/smia/` page, `/tts` cache rows (invalidated),
  `docs/06-smia.md`.
- **stabbur:** the queued, unbuilt `stabbur-tts-audio` must be amended to
  this contract before it builds. **This change does not make that
  amendment** (operator: smia only, 2026-12-08); nothing under `stabbur/` is
  edited here. The owed work goes in the batch's OPERATOR-CHECKLIST.md.
- `hover-translate` does not call `/tts`.
- No device-plane surface is touched (`docs/11`).
