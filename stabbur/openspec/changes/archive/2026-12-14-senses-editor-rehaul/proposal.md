# Proposal — senses-editor-rehaul

Batch `stabbur-ui-review`, package `stabbur senses & expressions editor
rehaul`, change 1 of 4 (operator split, 2026-12-14). The smia half is
`smia/openspec/changes/sense-synonym-lists`. The two deploy together.

## Why

The operator's live review of `stabbur-senses-model` found the senses editor
hard to use on both phone and PC:

- A sense language holds one string, with synonyms joined by `/` here, `,`
  or `;` there. Nothing can compare them (`a duck` vs `duck`), move one, or
  drop one.
- Deleting an example goes through "move to new sense / Unsorted".
- The suggestion sheet and the Related drawer only show examples as a count,
  so an example cannot be taken without its whole sense.
- An expression that is really a use of this word cannot be pulled in.
- Prefill skips a note that already has a sense.
- Similar expressions are scattered across the drawer.
- The Senses sheet has no per-provider query, and the Related drawer has no
  query at all.

## What Changes

- **SR1** A sense's definition per language is a **list** of short items
  (pills), compared case-insensitively ignoring a leading article / `to`.
- **SR2** One migration splits every stored definition string on ` / `.
- **SR3** The editor draws pills: edit, add, delete, drag between senses,
  lines and gaps. On phone the same actions come from action sheets.
- **SR4** × deletes an example directly. A multi-step undo/redo covers every
  senses edit.
- **SR5** Senses sheet rows show their examples, each takeable on its own.
- **SR6** Related drawer rows show sense lines and examples. Either one can be
  pulled into a sense (or Unsorted) as a plain example.
- **SR7** Merging a suggestion unions pills instead of joining with ` / `.
- **SR8** Prefill adds the base provider's senses to a note that already has
  some, folding those that share a pill.
- **SR9** A note created from the Related drawer defaults to type
  `expression`.
- **SR10** Related drawer: spelling variants merge into one row, and the
  rest sort so related expressions sit together.
- **SR11** The Senses sheet and Related drawer get the shared query + ↻, and
  ✎ per provider in Provider grouping.

## Capabilities

### Modified Capabilities
- `notes-schema`: definition values are lists; migration.
- `notes-read-api`: `senses[].definition[lang]` is an array of strings.
- `note-editor`: pills, direct delete + undo, examples in the sheet and
  drawer, expression pull, Related grouping and query, default type.
- `note-triage`: Senses Prefill adds to existing senses and folds duplicates.

## Impact

- `stabbur/ui/ui.js`, `ui.css`, `db/models.py`, a new Alembic migration,
  `routes/` note validation.
- **Read API shape changes again** (D172 already broke the Mjølnir builder,
  and card building stays suspended until the builder package adapts). ADR
  D173.
- Depends on smia `sense-synonym-lists` (lists on the wire). Deploy both
  together.
