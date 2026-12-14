# Design — note-list-filters

Mockup: `mockups/stabbur-note-list-filters.html`. The operator accepted v1
on 2026-12-14 ("everything else is perfect"), with three amendments now in
v3: the Translation cell is cut, the Complete column is gone, and the pager
is new. Build it 1-1.

**NL1. One model, one component.**
- A filter set is: status (single), type, part of speech, origin (multi),
  source language (single), presence per field (any/has/missing), created
  range, updated range, search term + scopes, and sort (column + direction,
  or Best match).
- The Notes list's filter sheet (phone), its desktop pickers and the queue
  editor all draw from the same sections in the same order. The queue editor
  adds only a Name field at the top and Delete / Save in its footer.
- "Triage these" makes an unsaved queue from the current set, sort included.
- A queue stores the full set. Built-in queues stay read-only.

**NL2. Date ranges.**
- Created and Updated each take a from date, a to date, or both (inclusive
  days, operator's local date). The quick chips Today, 7 days and 30 days set
  `from` relative to today and leave `to` empty.
- A queue stores a quick chip as relative (so "7 days" stays the last seven
  days), and a typed date as absolute.
- Active chips read `Created last 7 days`, `Updated 1 Dec – 10 Dec`,
  `Created from 3 Dec`, `Updated until 10 Dec`.

**NL3. Presence.**
- Fields: Audio, IPA, Inflections, Senses, Unsorted examples, Translations,
  Headword. Each one is Any / Has / Missing.
- "Missing" keeps the existing rule: NULL or empty for its type.
- This replaces the list's Audio and Missing filters and the queue's old
  presence set, which still named context and lemma.

**NL4. Sort by any column.**
- Columns: Text, Type, Part of speech, Translation, Origin, Status, Audio,
  Created, Updated.
- Desktop: clicking a header sorts by it; clicking the active header flips
  the direction; ▲/▼ marks the active one.
- First direction: Created, Updated and Audio start descending, the others
  ascending.
- Ties are broken by text A–Z.
- Sorting is server-side, so paging stays consistent.

**NL5. Search.**
- It matches text, headword, sense pills, examples (sense and unsorted) and
  translations, case-insensitively and as a substring. It never matches a
  JSON key.
- Scope chips Text / Senses / Examples / Translations show while a term is
  present. All are on by default, and at least one stays on.
- While a term is present and no column was picked, the order is **Best
  match**: exact text, then text starts with the term, then the rest, each
  tier shorter text first, then A–Z. Picking a column overrides it, and
  Best match can be picked back.
- The phone sheet's Search section mirrors the top search box (the same
  value).

**NL6. Table.**
- The Complete column, its bar and the `complete_*` sorts are gone from the
  list and from queues.
- The table never grows wider than the page.
- Translation, and Text when it's very long, are cut with `…`, with the full
  value as a tooltip.

**NL7. Pager.**
- `« ‹ [n−3 … n … n+3] › »` followed by `a–b of N`. The current page is
  filled. « and ‹ are disabled on page 1, › and » on the last page.
- Changing any filter, the search, the sort or the page size returns to
  page 1.
- **Rows per page** is a picker beside the pager: 25 / 50 / 100 / 200,
  default 50 (operator, 2026-12-14). It is an operator setting stored
  server-side (D165), so it is the same on every device. The mockup also
  offers 5, only so its 22 fixture notes span several pages; 5 is not an
  app option.

## Deferred to the builder (tier 2)
- Exact query-param names and the relevance SQL.
- How the stored-queue mapping runs (on read, or as a one-time settings
  rewrite). It must be idempotent.
