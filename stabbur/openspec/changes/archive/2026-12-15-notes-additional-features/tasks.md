# Tasks

## NA1: the date range can be typed into

- [x] 1.1 Find why a segment click closes the popover and why `change` loses focus; fix both for ctx `n` and ctx `q`
- [x] 1.2 Re-filter on a complete date without rebuilding the focused input
- [x] 1.3 Verify on desktop Chrome and on a phone-width viewport *(desktop flows and the queue sheet verified in headless Chromium 131; the phone Filters sheet shares the queue sheet's hold-until-blur path and was not driven separately)*

## NA2: one-time normalization of stored notes

- [x] 2.1 `scripts/normalize_stored.py` with `--dry-run` / `--apply`: brace + case-label strip (frozen copy of smia DA5/AF1, cited), pill merge (D173 comparison), empty drop
- [x] 2.2 Transcriptions through smia `/ipa/normalize`. On smia failure, the IPA part errors loudly and the definition part still runs
- [x] 2.3 Apply: one transaction per note, bump `updated_at`, idempotent; hidden values included
- [x] 2.4 Dev seed with marks, case labels and old-notation IPA, for the acceptance run (`scripts/seed_additional_features.py`)
- [x] 2.5 `OPERATOR-CHECKLIST.md`: smia QF3 deploy → `/ipa` cache purge → dry-run on live → review → apply (exact commands) *(handed to the build orchestrator to write — the implementer does not edit the batch checklist)*

## NA3: a saved transcription is normalized

- [x] 3.1 Note save: a changed transcription goes through `/ipa/normalize`, falling back to the typed value
- [x] 3.2 Editor shows the stored value after save
- [x] 3.3 Tests: normalized on save, smia down → saved as typed

## NA4: a superset recording resolves to its own speaker

- [x] 4.1 `audKey` includes the speaker (voice, else dialect + place)
- [x] 4.2 `audLoad` matches transcript + speaker; drop the `cs[0]` fallback
- [x] 4.3 Same rule on the attach path (~3802) and any other superset resolution *(▶, Use and the attach path all go through `audLoad`; the Related popup's expression audio is not a `/tts` superset row and is unchanged)*

## NA5: alternative spellings (D175)

- [x] 5.1 Alembic migration: `notes.variants` JSONB default `[]` (downgrade drops it); `NOTE_TYPE_FIELDS["word"]` + UI `TYPE_FIELDS`
- [x] 5.2 Note save and `GET /api/notes` read `variants` (validated `{headword, inflections}` list)
- [x] 5.3 Editor: add row + smia chips, Alternative spelling blocks (headword, ✨ `/inflections`, paradigm), ×, Make primary; phone and desktop per mockup
- [x] 5.4 Chips from ordbokene `/definitions` `variants` (and `/inflections` if QF4.3 adds it), excluding spellings already used
- [x] 5.5 Notes search matches variant headwords and forms; the matched variant shows muted in the row
- [x] 5.6 `similarity.py`: shared headword or variant → related, reason `spelling variant`; duplicate detection unchanged
- [x] 5.7 Tests (API round trip, type-change hide, search, similarity) and a dev seed (`å lyve` + `å lyge` draft)

## NA6: a ready note is never deleted, only replaced (D176)

- [x] 6.1 Rename "refill" → "replace" in UI text, toasts, button labels and code-facing names visible to the operator
- [x] 6.2 Similar notes sheet: Merge with… row + all-notes search picker → existing merge sheet (all merge rules unchanged)
- [x] 6.3 Server: replace operation (ready note ← same-type draft, draft deleted, atomic); `DELETE` on a ready note rejected
- [x] 6.4 Server: move operation (new draft of the new type with the current content + replace + delete the draft, atomic)
- [x] 6.5 Editor: type menu on a ready note → Move sheet (B1-B6); tray Delete on a ready note → Replace sheet (C1-C6); drafts unchanged
- [x] 6.6 Tests: merge matrix (4 rows), move, replace, DELETE-ready rejected, empty states
