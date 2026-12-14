# Tasks

## 1. Settings model

- [ ] 1.1 Alembic migration: drop `examples_count`, `examples_max_providers`; add expression-provider set + per-provider counts with 0–10 bounds (design S5, Migration Plan)
- [ ] 1.2 `settings_store.py`: defaults (S5), sheet-count default = max(5, largest count), per-provider count ≤ sheet count validation (S6)

## 2. Lookup

- [ ] 2.1 Examples requests use `query` (renamed from `text`) and send `limit` = sheet count, the note's canonical `pos`, and a noun's article prefixed to `query`; read `example` instead of `text` (S7)

## 3. Examples sheet (mockup 1-1)

- [ ] 3.1 Row: type icon, sentence, abbreviated pos (match accent), translation line, sense line; no labels, no source, no expression examples (S1)
- [ ] 3.2 Type filter chips with icons and counts; empty-box line (S2)
- [ ] 3.3 Compact + on expression rows; dialog; Create → new draft expression note, toast with Open, ✓ on the row (S3)
- [ ] 3.4 Read `translations {en, de}` (not `translation`): one `/`-joined line in the row; en/de prefill in the dialog (S1, S3 v4)
- [ ] 3.5 Speaker mark on rows with `audio`; dialog Audio section via `/tts` on open, pick → stored as the new note's audio blob, "No audio" option (S3 v4)
- [ ] 3.6 `dictcc_api` in the Examples provider order (after leipzig), sheet box, expressions switch default on, no count (S9)

## 4. Prefill

- [ ] 4.1 Expressions of switched-on providers first, then per-provider counts, de-duplicated, appended; Force replaces (S4)

## 5. Settings page (mockup 1-1)

- [ ] 5.1 Expressions switches, per-provider steppers, sheet count, restating line; remove the two old controls (S5, S6)

## 6. Docs

- [ ] 6.1 Amend `stabbur/CLAUDE.md` "Part of speech orders candidates": `/examples` now sends `pos` and smia orders (smia-provider-unification X3). The section's remaining claims — the `[tag]`-in-`context` parsing, the English→Norwegian tag mapping, and "No `pos` parameter is ever sent to smia. The ordering is stabbur's own" — are retired kind by kind by the other four stabbur changes; `stabbur-tts-audio` (the last) rewrites the section whole

## 7. Verification

- [ ] 7.1 Tests for settings validation, migration, prefill walk
- [ ] 7.2 Verify acceptance.md A01–A27 in the browser against the mockup, desktop + phone, light + dark
