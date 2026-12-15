# Tasks — senses-editor-rehaul

Build after smia `sense-synonym-lists` is applied (lists on the wire).
Mockup: `mockups/stabbur-senses-rehaul.html` (1-1).

## 1. Model and migration
- [x] 1.1 Note validation accepts `definition[lang]` as a non-empty list of strings and rejects a bare string (SR1)
- [x] 1.2 Pill equality helper shared by merge, Prefill and drag (SR1), server and UI
- [x] 1.3 Alembic migration: split stored definitions on ` / `; downgrade joins (SR2)
- [x] 1.4 Read API returns lists (SR2a); update `notes-read-api` docs and D173

## 2. Editor (SR3, SR4)
- [x] 2.1 Pills in open/closed sense rows; inline edit, `,` chains, `+`, ×, `+ lang`
- [x] 2.2 Desktop pill drag: to line, to sense, to gap
- [x] 2.3 Phone action sheets for pill and example (Edit, Move to…, Delete)
- [x] 2.4 Direct example delete with "Deleted · Undo" toast
- [x] 2.5 Multi-step undo/redo beside the Senses label, keyboard shortcuts

## 3. Senses sheet (SR5, SR7, SR11)
- [x] 3.1 Rows show pills and examples; per-example drag and Use; Used marks
- [x] 3.2 Merge is a pill union (SR7)
- [x] 3.3 ✎ per-provider query on provider boxes; shared query + ↻ in both groupings

## 4. Related drawer (SR6, SR9, SR10, SR11)
- [x] 4.1 Rows show sense lines and examples; pull either into a sense/Unsorted
- [x] 4.2 Sense line → example mapping (complement, bracketed nb explanation, en/de)
- [x] 4.3 Variant merge by comparison forms; Expression grouping sorted by form minus headword
- [x] 4.4 Create popup defaults to type `expression`
- [x] 4.5 Shared query + ↻ and ✎ per provider

## 5. Prefill (SR8)
- [x] 5.1 Senses Prefill adds to existing senses, folding those that share a pill

## 6. Verify
- [x] 6.1 Every criterion in `acceptance.md` observed in dev compose — initially blocked (claude-in-chrome hung on the operator Basic Auth gate), then unblocked once the operator logged in once in a plain tab to seed a cached credential. Full 32-criterion live pass: 29 PASS; 2 of the 3 initial fails were automation artifacts (a hover-revealed button the synthetic mouse click didn't reliably hit — confirmed working via a direct DOM click); 1 was real and fixed (commit `f0e1172cb`: a pulled example could carry a stray internal `id`). See `batches/stabbur-ui-review/OPERATOR-CHECKLIST.md`.
- [x] 6.2 OPERATOR-CHECKLIST: migration step, deploy together with smia `sense-synonym-lists`
