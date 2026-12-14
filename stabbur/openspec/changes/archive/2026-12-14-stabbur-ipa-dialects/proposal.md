> **SUPERSEDED (2026-12-10) by `stabbur-senses-model`** — written against the pre-afterfixes smia contract; do NOT build. Kept for its record; anything still valid is carried over explicitly in `stabbur-senses-model/design.md`.

## Why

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
