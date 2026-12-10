# Tasks — stabbur-senses-model

Grows as items are locked. Acceptance criteria are in `acceptance.md`.
Superseded changes are listed in `proposal.md`. Do not build any of them.

## 1. Item A — note model and fields per type

- [ ] 1.1 Schema:
  - add `senses` (JSONB) and `unsorted_examples` (JSONB) (SM1, SM3);
  - rename `lemma` → `headword` (SM8);
  - drop `examples` after the migration moves it (SM10).
- [ ] 1.2 One Alembic migration implementing SM10 exactly. `downgrade`
      refuses. Spell the one-time step out in the batch's
      OPERATOR-CHECKLIST.md, including that examples on listening,
      pronunciation and grammar notes are deleted.
- [ ] 1.3 Notes API (authoring + `GET /api/notes`): new fields, no `lemma`
      or `examples`, word notes return empty `translations` (SM11).
- [ ] 1.4 Capture promotion writes `context_text` to `unsorted_examples`
      (SM3). For listening, pronunciation and grammar it writes nothing.
- [ ] 1.5 Import/merge paths (`scripts/import/`, `routes/notes.py` merge)
      read and write the new fields.
- [ ] 1.6 Editor shows fields per type, desktop and phone (SM5). A type
      change hides fields and never deletes them (SM7).
- [ ] 1.7 ADR in `docs/07-decisions.md`: stabbur's senses model and the
      accepted builder break (SM11). Update `stabbur/CLAUDE.md`
      (translations meaning, lemma → headword).
