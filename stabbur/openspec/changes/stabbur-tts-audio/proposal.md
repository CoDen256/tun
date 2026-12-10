> **SUPERSEDED (2026-12-10) by `stabbur-senses-model`** — written against the pre-afterfixes smia contract; do NOT build. Kept for its record; anything still valid is carried over explicitly in `stabbur-senses-model/design.md`.

## Why

The `/tts` half of the batch `shadow-smia-pronunciation` package *smia
provider data, PoS ownership & responses*. smia's
`provider-contract-unify` (design X1–X3, DT1–DT5, KT1–KT4) now filters
dict.cc to exact-headword recordings, merges a shared recording's parts of
speech into a list, carries the senses it reads for, deduplicates kaikki,
and accepts the `pos` hint (with gender arriving as the article in
`query`). This is the stabbur side:

- the Audio sheet still parses a `[noun]` tag out of `context`
  (`contextPosTag`), maps it through `POS_TAG_ALIASES`/`normalizePosTag`
  and re-orders candidates with `orderByPos` — the last client-side
  provider logic left after the translations, IPA, inflections and
  examples walks (`smia-pure-client` S4 kept these alive only until this
  walk);
- the audio lookup sends no `pos` hint and no article, so a
  recording shared by several senses arrives labelled with whichever
  sense dict.cc listed first — the operator's `rett` bug, where an
  adjective note could not take the one recording of `rett`;
- a candidate with a `context` prints the phrase **twice**: the row's
  headline is `context || query` and its sub-line is
  `[context, voice].join(' · ')`.

It also carries the one item of this package with no smia side: Prefill
runs all six kinds at once, so the slow kinds start before the operator
has seen *which word* smia thinks the note is about.

## What Changes

- **Request:** the audio lookup sends `{query, lang, pos?}` — `pos` from
  the note, and for a `substantiv` note its inflections `article`
  prefixed to `query`, exactly as `smia-pure-client` S1 does for
  `/translations`. There is no `gender` field anywhere in the API (smia
  D2b). The query stays the note's lemma-or-text; stabbur no longer strips
  anything (smia does, X1).
- **Candidate rows** render smia's fields with no parsing: the phrase read
  **once** as the headline, a PoS badge from the candidate's `pos`
  **list** (`adv / adj / subst`, with the article appended when any
  reading is a noun: `· en`),
  highlighted when the note's PoS appears in the list, absent entirely
  when the candidate has no `pos` (kaikki); `sense` and `voice` on the
  muted sub-line.
- **Prefill** takes `candidates[0]` of the first provider that answers
  (X2); no client ordering.
- **Removed:** `contextPosTag`, `POS_TAG_ALIASES`, `normalizePosTag` and
  `orderByPos` — with this change no kind re-orders or re-tags in the
  client, so all four are deleted rather than left unused.
- **Two-stage Prefill** (new, operator 2026-12-06): stage 1 runs
  `/inflections` alone — the only lookup needing no hint, and the one that
  fills lemma, PoS, gender and the paradigm. Prefill then pauses with a
  strip offering **Continue prefill** and a countdown; stage 2 (ipa,
  translations, examples, audio) starts on the button or when the
  countdown runs out, and editing the PoS or the article restarts the
  countdown. Settings → Enrichment gains the toggle (off = today's
  behaviour), the delay, and a per-kind Stage 1/Stage 2 choice with
  `inflections` fixed.
- **Lemma gains a provenance tag** (it has none today), since stage 1 is
  what fills it.

## Capabilities

### Modified Capabilities
- `note-editor`: Audio sheet rows, the PoS-list badge, the de-duplicated
  context line, the Prefill pause strip, Lemma provenance.
- `note-triage`: the audio lookup's hints; Prefill in two stages.
- `operator-settings`: the two-stage prefill toggle, delay and per-kind
  stage choice.

## Impact

- `stabbur/ui/ui.js`: the audio branch of the enrichment request builder
  and of `candidatesFrom`, the candidate row renderer, `PREFILL_STEPS`,
  `PREFILL_ORDER`/`prefill`, the settings page, and the deletion of the
  four helpers. `stabbur/ui/ui.css`: the pause strip.
- `stabbur/routes/enrich.py` stays a pass-through; `stabbur/settings_store.py`
  gains the three settings keys with defaults (off, 5 s, every optional
  kind in stage 2).
- No migration. Stored audio blobs are untouched; smia's `rec_id → sha256`
  memo (DT3) means a re-prefill of the same word no longer stores a second
  blob of one recording.
- Depends on `smia/openspec/changes/provider-contract-unify`. **Builds
  after** `smia-pure-client`, `stabbur-ipa-dialects`,
  `stabbur-inflections` and `stabbur-examples-types` — all five edit the
  same `ui.js` regions, and this one deletes helpers the others stop using.
- Visible in `mockups/stabbur-tts-prefill.html`, implemented **1-1** (its
  floating switcher and phone frame are mockup chrome only).
