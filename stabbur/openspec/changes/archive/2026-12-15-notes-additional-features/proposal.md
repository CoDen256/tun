# Proposal

stabbur half of package `additional features`, batch `stabbur-ui-review`
(design session 2026-12-15). The change grows item by item as the operator
locks each one in. The smia half is `smia/openspec/changes/query-forms-and-spellings`.

## Why

NA1. The Created/Updated date range in the notes list cannot be typed into.
Clicking the `mm` or `dd` segment of a From/To field closes the filter
popover before a date can be entered.

NA2. Notes stored before smia's `dictionary-adapter-fixes` DA5 and
`dictionary-adapter-afterfixes` AF1 still carry dict.cc's `{m}`/`{f}`/`{n}`
gender marks and case-only `[Akk.]`/`[Dat.]` labels in their sense
definitions (`Typ {m}`), many folded in by the D172 migration `5b8e2c7d1f43`.
Stored transcriptions predate the unified IPA notation (`ipa-afterfixes`, D174).

NA3. A hand-typed or pasted transcription is saved as typed, so the standard
drifts again after the cleanup.

NA4. A superset `/tts` row (`audio: true`, no `sha256`) is resolved by asking
`/tts` for its transcript and taking the transcript match, or else the
first hit, and it is cached under provider + transcript only. Two speakers
recording the same phrase (`et gull` on dict.cc) both play the first
speaker's audio.

NA5. A word can have several accepted spellings (`lyve`/`lyge`/`ljuge`/`juge`,
`skåre`/`score`), and each has its own paradigm. stabbur stores one
headword and one paradigm, so the operator cannot record them, search by
them, or switch which one leads.

NA6. Merge is offered only for notes that similarity surfaced. A ready
note's type switches in place, although its card is already on the phone,
and deleting a ready note tombstones it, which retires its card. The
operator wants one rule: a ready note is never deleted, only **replaced**.

## What Changes

- **NA1:** The date-range fields can be typed into segment by segment and
  picked from the calendar, and the popover stays open throughout. The same
  applies in the queue editor's filter sheet.
- **NA2:** One operator-run command, `normalize-stored`, with `--dry-run`
  and `--apply`. It strips gender marks and case-only labels from every
  sense definition pill (merging pills that become identical, dropping
  empty ones) and re-normalizes every transcription through smia's
  `/ipa/normalize`.
- **NA3:** Saving a note runs a changed transcription through
  `/ipa/normalize`. If smia is unreachable, the value is saved as typed.
- **NA4:** A superset row is identified by provider + transcript + speaker
  (dict.cc `voice`; pygmalion `dialect` + `place`), and resolves only to that
  speaker's recording, never falling back to another speaker.
- **NA5:** Word notes get `variants: [{headword, inflections}]`, edited as
  optional **Alternative spelling** blocks under the main paradigm (accepted
  mockup `mockups/spelling-variants.html`). smia's variants are offered as
  chips, Make primary swaps, and search and similar notes match variants.
  Pronunciation stays note-level. D175.
- **NA6:** A ready note is never deleted, only **replaced** from a
  same-type draft (the wording replaces "refill" everywhere). Merge with any
  note through a search, moving a ready note to another type (content into a
  new draft, the ready note replaced), and Delete on a ready note = Replace.
  The server rejects `DELETE` on a ready note. D176. Accepted mockup:
  `mockups/merge-any-and-type-move.html`.

## Capabilities

### New Capabilities
- none

### Modified Capabilities
- `notes-browser`: the date-range fields stay open and focused while typing.
- `notes-schema`: stored definitions and transcriptions are normalized once, by an operator-run command.
- `note-editor`: a saved transcription is normalized.
- `smia-enrichment`: a superset recording resolves to its own speaker.
- `notes-schema`, `notes-read-api`: word notes carry `variants`.
- `note-editor`: Alternative spelling blocks.
- `notes-browser`, `similar-notes`: variants are searched and matched.
- `similar-notes`: merge with any note; "refill" renamed "replace".
- `notes-authoring`: a ready note cannot be deleted.
- `note-editor`: Delete on a ready note replaces it; a ready note's type change moves it.

## Impact

`stabbur/ui/ui.js` (the filter popover and the `change` handler around the
date fields), a new `stabbur/scripts/normalize_stored.py`, the note save route
(`routes/notes.py`), and `smia_client.py`. **Needs smia's
`query-forms-and-spellings` QF3 deployed first.** NA5 adds an Alembic
migration (a `variants` column) and changes `db/models.py`, `similarity.py`, the
notes search and the read API.
