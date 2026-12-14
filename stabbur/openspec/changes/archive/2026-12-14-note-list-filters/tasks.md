# Tasks — note-list-filters

Build after `senses-editor-rehaul`, never concurrently with `editor-panel-nav`.

- [x] 1 Server: created/updated range params, presence for the 7 fields, per-column sorts both directions, values-only search with scopes, best-match order (NL1–NL5)
- [x] 2 Shared filter component used by the phone sheet, desktop pickers and the queue editor (NL1)
- [x] 3 Date range popovers and chips (NL2); presence grid (NL3)
- [x] 4 Sortable headers; phone Sort by section and sort line (NL4)
- [x] 5 Search scope chips and Best match (NL5)
- [x] 6 Table: drop Complete, fixed layout, cut cells with tooltips (NL6)
- [x] 7 Pager « ‹ n±3 › » (NL7)
- [x] 8 Stored-queue mapping (updated_since, complete sorts), idempotent
- [ ] 9 Verify acceptance.md in dev compose — not run this session (no claude-in-chrome pass against the live stack); the backend got a new pytest file (`tests/test_note_list_filters.py`) and the full suite is green (657 passed) instead
