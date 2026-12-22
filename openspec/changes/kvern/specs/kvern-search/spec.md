# Spec Delta

## Purpose

kvern finds subtitle lines by what was said, forgiving about word forms by default, exact on request, and ranked the way the operator decided.

## ADDED Requirements

### Requirement: A query matches all word forms unless quoted

A bare word SHALL match every form of the word that occurs in the subtitles, in Bokmål and Nynorsk. Text in double quotes SHALL match only exactly those words in that order. Case SHALL be ignored.

#### Scenario: Forms
- **WHEN** the query is `gå på trynet`
- **THEN** "Han gikk på trynet" and "har gått på trynet" are found as well as "gå på trynet"

#### Scenario: Quotes
- **WHEN** the query is `"gå på trynet"`
- **THEN** only lines containing exactly "gå på trynet" are found

### Requirement: Query operators

The query SHALL support:
- `*part*`, `part*` and `*part`: the part inside, at the start of, or at the end of a word;
- `-word`: without this word in any form, and `-"phrase"`: without exactly this phrase;
- `a | b`: either one.

Quoted and unquoted parts can be mixed; all must match within the same line.

#### Scenario: Part of a word
- **WHEN** the query is `*fisk*`
- **THEN** a line with "laksefisket" is found

#### Scenario: Exclusion
- **WHEN** the query is `hund -naboen`
- **THEN** no result contains "naboen" or another form of "nabo"

#### Scenario: Either
- **WHEN** the query is `kanskje | sikkert`
- **THEN** lines with either word are found

### Requirement: Word forms are visible and can be dropped

For each bare word with several forms, the forms being searched SHALL be offered individually. Dropping a form SHALL remove lines that match only through it. The typed form itself SHALL NOT be droppable. Changing the query SHALL bring all forms back.

#### Scenario: Drop a form
- **WHEN** the query is `gå på trynet` and the operator drops `gikk`
- **THEN** "Han gikk på trynet" disappears, and the counts and years follow

### Requirement: Best match ranks exact first, then category, then newest

"Best match" SHALL order lines by match type first: (1) exactly as typed, (2) other forms in the same order, (3) all words in the same line in any order. Within a type it SHALL follow the operator's "Order in results", then newest first. A part-word match counts as exact.

#### Scenario: Match type beats category
- **WHEN** Drama is above News, News has "Regjeringen kan gå på trynet" and Drama has "Han gikk på trynet"
- **THEN** the News line comes first

#### Scenario: Category decides between equals
- **WHEN** Drama is above News and both have an exact match
- **THEN** the Drama line comes first

#### Scenario: Words apart
- **WHEN** the query is `hund bil`
- **THEN** lines containing both words anywhere are found, after any line where they stand together

### Requirement: Other sort orders

Results SHALL also be sortable by newest, oldest and shuffle. Newest and oldest SHALL be purely by date and ignore category order. Shuffle SHALL stay stable while scrolling and change when chosen again.

#### Scenario: Newest
- **WHEN** the sort is Newest
- **THEN** a newer line in the last category comes before an older line in the first

### Requirement: One per show or every line

Results SHALL be shown either as one line per show, with the show's best line and the number of further lines, or as every line. The choice SHALL be a stored setting, and one per show is the default. When exactly one show is selected as a filter, every line SHALL be shown.

#### Scenario: Unfolding
- **WHEN** a show has 4 matching lines and results are one per show
- **THEN** its best line is shown with "3 more", and choosing it shows the other three in place

### Requirement: Filters with counts

Results SHALL be filterable by one or more categories, one or more shows, a range of years, and language (both, Bokmål, Nynorsk). By default translated shows and expired programmes SHALL be left out; each can be included. Each choice SHALL show how many lines it would give with the other filters in place. Results SHALL include the number of lines per year.

#### Scenario: Counts respect the other filters
- **WHEN** the years 2018–2023 are selected and the category filter is opened
- **THEN** the number beside each category counts only lines from 2018–2023

#### Scenario: Translated shows
- **WHEN** a show is classified as translated
- **THEN** its lines appear only after "Include translated shows" is switched on

### Requirement: Categories switched off for results are hidden

A category switched off in "Order in results" SHALL be absent from results, counts, saved-search news and links, and SHALL still be downloaded. Selecting it, or a show in it, as a filter SHALL show it for that search. The change SHALL apply from the next search.

#### Scenario: Children off
- **WHEN** Children is switched off for results
- **THEN** the next search shows no children's lines, and children's programmes are still being downloaded

### Requirement: Ignoring a show or an episode

The operator SHALL be able to ignore a show or a single episode from any of its lines. It SHALL vanish at once from results, counts, saved-search news and links, whatever the filters. The operator SHALL be able to undo it immediately and to restore it at any later time.

#### Scenario: Ignore and undo
- **WHEN** the operator ignores a show from a result and presses Undo
- **THEN** the show disappears from the results and counts, then returns in the same place

#### Scenario: Restore later
- **WHEN** an ignored show is restored from the library or the settings
- **THEN** its lines are found again by the next search

### Requirement: Saved searches show what is new

A saved search SHALL keep the query, dropped forms, filters and sort. It SHALL show how many matching lines were added since it was last opened, and opening it SHALL reset that number. The last 7 different searches SHALL be kept as recent. Both SHALL be the same on every device.

#### Scenario: New lines
- **WHEN** a nightly check adds 2 lines matching a saved search
- **THEN** it shows "2 new" until it is opened

#### Scenario: Ignored lines are not news
- **WHEN** the only new matching lines belong to an ignored show
- **THEN** the saved search shows nothing new

### Requirement: Every search has an address

The query, dropped forms, filters and sort SHALL be part of the page address, so that opening the address gives the same search.

#### Scenario: Shared between devices
- **WHEN** the address of a filtered search is opened on the phone
- **THEN** the same query, filters and sort are applied

### Requirement: Results appear while typing

On the full corpus, the first results of a typical query of one to four words SHALL be ready within 300 ms on the server.

#### Scenario: Common word
- **WHEN** the query is `det` on the full corpus
- **THEN** the server answers with the first page within 300 ms

### Requirement: No hits leads somewhere

When nothing matches, the system SHALL offer only changes that would give results, each with its number of lines.

#### Scenario: Wrong years
- **WHEN** a query has no hit in the selected years and 1 in all years
- **THEN** "Search all years" is offered with "1 line", and no option that would give nothing is offered
