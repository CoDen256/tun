# Spec Delta

## MODIFIED Requirements

### Requirement: The notes list has rich filters and sorts
The notes browser SHALL filter, server-side and combinable, by:
- status (any, draft, ready)
- type (any subset)
- part of speech (any subset of the supported classes)
- origin (any subset of manual, capture, import)
- source language
- presence of each of Audio, IPA, Inflections, Senses, Unsorted examples,
  Translations and Headword (any, has, missing)
- created range and updated range (from, to, or both; quick Today, 7 days,
  30 days)

It SHALL sort by any column (Text, Type, Part of speech, Translation, Origin,
Status, Audio, Created, Updated) in either direction, and, while a search
term is present and no column was picked, by best match.

The text search, paging and total from the existing browsing requirement
apply on top of these filters.

Every active filter SHALL be shown as a removable chip, plus "Clear all".
The result count SHALL update with every change.

The layout differs by width:
- **Phone:** one "Filters" button with an active-count badge opens a filter
  sheet, holding every filter section and a Sort by section, whose primary
  button reads "Show N notes". Rows are stacked: the headword, audio and
  status glyphs on the right, and one dim line of type · part of speech ·
  first translation · updated.
- **Desktop:** a bar of filter buttons with custom menus above a table with
  columns Text, Type, Part of speech, Translation, Origin, Status, Audio,
  Created, Updated; a header click sorts by that column and a second click
  flips it.

"Triage these" SHALL open the belt over exactly the current filtered set, in
its current order.

#### Scenario: Adjectives without audio
- **WHEN** the operator filters part of speech = adjektiv and Audio = missing
- **THEN** only adjectives without audio are listed, two removable chips show the filters, and the count matches the rows' total

#### Scenario: Least complete first
- **WHEN** the operator opens the sort choices on desktop or phone
- **THEN** no completeness sort is offered (`note-list-filters` NL6 removed it), and a stored `complete_asc` sort reads as Updated, newest first

#### Scenario: Created in a range
- **WHEN** the operator sets Created from 2026-11-01 to 2026-11-30
- **THEN** only notes created in November 2026 are listed and a chip reads `Created 1 Nov – 30 Nov`

#### Scenario: Header sort flips
- **WHEN** on desktop the operator clicks the Origin header twice
- **THEN** rows are ordered by origin A–Z after the first click and Z–A after the second, with ▼ on the Origin header

#### Scenario: Phone filter sheet
- **WHEN** at 390 px the operator opens Filters, picks verb, and presses "Show N notes"
- **THEN** the sheet closes, a "verb" chip is shown above the list, and N rows' worth of results are in the paged total

## ADDED Requirements

### Requirement: Search matches values and ranks by match
The search SHALL match, case-insensitively as a substring, only the values
of text, headword, sense pills, examples and translations, limited by the
scope chips (at least one on), and SHALL never match a stored key name.
With a term and no picked column, results SHALL be ordered exact text, then
text starting with the term, then the rest.

#### Scenario: fyr
- **WHEN** the operator searches `fyr` with no column sort picked
- **THEN** `fyr` is listed before `fyre`, which is listed before `ta fyr`

#### Scenario: Key names do not match
- **WHEN** the operator searches `definition`
- **THEN** a note whose only occurrence of that string is a JSON key is not listed

### Requirement: The table never overflows
The notes table SHALL never be wider than its page. A long translation or
text SHALL be cut with `…` and show its full value as a tooltip. There SHALL
be no Complete column.

#### Scenario: A very long translation
- **WHEN** a listed note's first translation is 120 characters long
- **THEN** its cell ends in `…`, the table's width equals its container's, and no column is shifted off screen

### Requirement: The pager reaches any page
The pager SHALL show «, ‹, the pages from current−3 to current+3 that exist
(current marked), ›, », the shown range of the total, and a Rows per page
picker (25, 50, 100, 200; default 50) stored as an operator setting.
Changing a filter, the search, the sort or the page size SHALL return to
page 1.

#### Scenario: Jump to the last page
- **WHEN** 260 notes match and the operator, on page 1, presses »
- **THEN** page 6 is shown, the pager shows pages 3–6 with 6 marked, and › and » are disabled

#### Scenario: More rows per page
- **WHEN** the operator picks Rows 100 and later opens the Notes page on another device
- **THEN** both show up to 100 rows per page
