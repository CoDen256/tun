# Proposal — note-list-filters

Batch `stabbur-ui-review`, package `stabbur senses & expressions editor
rehaul`, change 3 of 4 (operator split, 2026-12-14). stabbur only. It builds
after `senses-editor-rehaul` (both edit `ui.js`), in either order with
`editor-panel-nav`, but never at the same time.

## Why

> stabbur note list improve search and order, i can't easily use any column
> as order, plus filters and sorters are different when making triage queue
> and just setting up note list, they should be the same, also would like to
> use more rich filters, like (created is from to)

Live review, 2026-12-14:
- A long translation widens the table and shifts everything to the right.
- The Complete column is not wanted.
- The pager only has ‹ and ›.

## What Changes

- **NL1** One filter-and-sort model and one filter component, shared by the
  Notes list and the queue editor.
- **NL2** Created and Updated become date ranges (from–to) with quick chips
  Today / 7 days / 30 days.
- **NL3** Has / Missing for each of: Audio, IPA, Inflections, Senses, Unsorted
  examples, Translations, Headword.
- **NL4** Sorting by any column, either direction. On desktop you click the
  header. On phone, and in the queue editor, it's the Sort by section.
- **NL5** Search matches values only (never JSON keys), has scope chips
  (Text / Senses / Examples / Translations), and ranks exact → starts with →
  contains while no column sort is picked ("Best match").
- **NL6** The Complete column, its bar and its sort are removed. The
  Translation cell is cut with `…`, and the table never grows wider than the
  page.
- **NL7** Pager: « First · ‹ · up to 3 pages either side of the current one ·
  › · Last » · the range "a–b of N" · a Rows per page picker (25/50/100/200,
  default 50, stored as a setting).

## Capabilities

### Modified Capabilities
- `notes-browser`: filters, sorts, search, table, pager.
- `note-triage`: queues use the same filter model and sorts.

## Impact

- `stabbur/ui/ui.js`, `ui.css`, and `routes/notes.py` (date-range params,
  per-column sorts, values-only search, relevance order).
- Stored queues are mapped once:
  - `updated_since` 24h/7d/30d becomes the equivalent relative Updated range;
  - `complete_*` sorts become Updated ▼.
- Completeness stays wherever else it is used (the editor's done-markers).
