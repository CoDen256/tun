## Why

> ## AMENDED 2026-12-08 by smia's `ipa-afterfixes` — read before building
>
> `/ipa`'s contract changed after this change was written. Every point below
> overrides what this change says; see
> `smia/openspec/changes/ipa-afterfixes/` for the rationale.
>
> 1. **Tone marks are `¹` and `²`, not `'` and `"`** (PA1). Every expected
>    literal in this change's acceptance (`"tœmːər`, `'tɑː 'poː`, `'seː`,
>    the `' …` placeholder) must be re-read in the new notation.
> 2. **`tokens` no longer exists** (PA6). The read-only per-token table in
>    S3/S4 and task 1.6 has **no data source** and must not be built. The
>    accepted mockup `mockups/stabbur-ipa-panel.html` still draws it — that
>    part of the mockup is void. **Nothing else in the mockup changes**, and
>    it was deliberately NOT redrawn by an agent: the operator accepted it,
>    so the operator decides what replaces that panel region (or whether it
>    simply disappears).
> 3. **A phrase candidate now carries `pos`** (PA4), like every single-word
>    candidate. The PoS badge logic applies to phrase rows too.
> 4. **A parenthesised complement is absent from the transcription** (PA5).
>    `ta (på)` yields `¹tɑː` — the old `'tɑː (pɔ)` shape is gone, so no
>    display path should expect parentheses inside an `ipa` string.
> 5. **A phrase carries one computed accent, per dialect** (PA3):
>    `ta opp` is `²tɑː ɔpː` in standard/east/central and `tɑː ˈɔpː` in
>    west/southwest/north. Candidates across dialects legitimately differ in
>    where the mark sits; this is not a bug to normalise away.
> 6. **`lemma` is a rejected request field** (PA8) — never send it.


stabbur's `ui.js` compensates for smia provider quirks:
- it strips and assembles IPA;
- it parses PoS tags out of context strings;
- it orders candidates by PoS (`orderByPos`, `contextPosTag`);
- it assembles phrase IPA from tokens (`assembleFromTokens`, `appendTranscription`).

The operator wants every merge and ordering decision in smia, and stabbur as a pure UI
client. This is the stabbur half of smia's `smia-provider-unification`, built up type by
type during the same design session. **Captured so far: IPA.**

## What Changes

- **IPA suggestions** consume smia's flat candidate list and group it by each
  candidate's `dialect`, rendering all six dialect sections from stabbur's own list
  (smia returns no candidate for a dialect it has no data for). stabbur sends the
  note's PoS as the hint, and prefixes a noun's article to `query`.
- **Prefill** for the transcription walks **dialect-major**: for each dialect in the
  operator's ordered dialect preference, it walks the providers in the operator's
  order, and takes the first non-partial candidate. Transcription prefill now waits for
  part of speech, as translations and audio already do.
- **Settings:** a new ordered dialect preference covering the six dialects. Default:
  standard, east, southwest, west, central, north.
- **Removed** (all done by smia now):
  - client-side IPA assembly (`assembleFromTokens`, the `…` gap marker);
  - appending a single token's transcription to the field;
  - the per-word / `joined` / `variety` handling;
  - the hover-only variety.
- The transcription field is no longer wrapped in `/…/` on display. smia's notation has
  no delimiters, and the display adds none.

## Capabilities

### Modified Capabilities
- `smia-enrichment`: transcription candidates are grouped by dialect; using one
  replaces the field.
- `note-triage`: transcription prefill walks dialect-major, carries the PoS hint, and
  never takes a partial candidate.
- `operator-settings`: an ordered dialect preference.
- `note-editor`: the assembled-phrase requirement goes; smia now assembles phrases.

## Impact

- `stabbur/ui/ui.js`: the IPA candidate parsing, the Prefill IPA step, the
  transcription display, and settings.
- `stabbur/routes/enrich.py` stays a pass-through, and the `pos` field passes through
  it.
- Depends on `smia/openspec/changes/smia-provider-unification`. Both are built in the same
  package.
- **UI:** the grouped suggestion-panel layout is **pending a mockup**. It is settled
  once the other types are designed, so one mockup covers the whole suggestion sheet.
- **Data:** a one-time, notation-only migration of every stored transcription to the
  new standard (S6). It calls smia's normaliser, runs as a dry run first, then
  `--apply`. It is a one-time step in OPERATOR-CHECKLIST.
