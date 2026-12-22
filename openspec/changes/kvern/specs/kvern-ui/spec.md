# Spec Delta

## Purpose

The pages the operator uses: Search, Library, Crawler and Settings, on desktop and phone. The approved mockup is the visual and behavioural contract and is implemented 1-1.

## ADDED Requirements

### Requirement: The UI is the approved mockup

Every page SHALL match `mockups/kvern-mockup.html` in layout, components, wording, colours, type, motion and behaviour, in light and dark, at desktop (from 1021 px), tablet and phone (from 380 px) widths. The only permitted differences are those listed in `design.md` under "Where the mockup stands in for something real". No explanatory text SHALL be added.

#### Scenario: Side by side
- **WHEN** the real UI runs on the mockup's own shows and lines and the same action is performed in both
- **THEN** both show the same screen, apart from the listed differences

#### Scenario: No sideways scrolling
- **WHEN** any page is opened at 390 px width
- **THEN** the page does not scroll sideways

### Requirement: Search page

The query SHALL be the large headline of the page and search as the operator types. Below it, in this order: the word forms, the lines per year, the filters with the number of lines and shows and the sort order, and the results. An exact match SHALL be marked solid yellow and another form underlined, with neighbouring matched words marked as one piece.

#### Scenario: Choosing years
- **WHEN** the operator drags across the year bars from 2018 to 2023
- **THEN** only those years are searched and a removable "2018–2023" filter appears

#### Scenario: One year
- **WHEN** the operator clicks one bar twice
- **THEN** the first click selects that year and the second clears it

#### Scenario: Query names a show
- **WHEN** the query is part of a show's title
- **THEN** a button to open that show appears beside the word forms

#### Scenario: Empty box
- **WHEN** the search box is cleared
- **THEN** saved searches (with "N new") and recent searches are shown

### Requirement: The line in its context

On desktop, the selected line SHALL be shown beside the results: the show's picture with the line as a subtitle on it, "Open at" with the time, the episode, a strip marking every hit in the episode, and the full transcript scrolled to the line. On tablet and phone the same content SHALL open as a sheet.

#### Scenario: Moving through results
- **WHEN** the operator presses the down arrow
- **THEN** the next line is selected and its context is shown

#### Scenario: Moving in the transcript
- **WHEN** the operator clicks a time in the transcript or a place on the strip
- **THEN** that line becomes the current one, on the picture and in "Open at"

#### Scenario: Searching a word from the transcript
- **WHEN** the operator clicks a word in the transcript
- **THEN** that word is searched, with all filters cleared

### Requirement: Opening NRK at the line

"Open at" and the play button of a result SHALL open NRK in a new tab at the line's time minus the lead chosen in settings: 0, 3 (default) or 6 seconds, never before the start. For an expired programme they SHALL be disabled.

#### Scenario: Lead
- **WHEN** a line starts at 12:04 and the lead is 3 seconds
- **THEN** the button reads "12:04" and NRK opens with `t=12m1s`

### Requirement: Actions on a result

Each result SHALL have a menu with: only this show, copy line, copy NRK link, ignore this episode, ignore this show. On tablet and phone the menu SHALL be in the sheet.

#### Scenario: Copy link
- **WHEN** the operator chooses "Copy NRK link"
- **THEN** the clipboard holds the NRK address with the time

### Requirement: Keyboard

`/` SHALL focus the search box, the arrows or `J`/`K` move through results, Enter opens NRK, `S` saves the search, `X` ignores the show. Esc SHALL close the topmost open layer, then clear the search. Letters SHALL do nothing special while typing in a field. The `?` button SHALL list the query syntax, with examples that run when clicked, and these keys.

#### Scenario: Esc closes one layer
- **WHEN** a filter list is open and Esc is pressed
- **THEN** only the list closes and the query stays

### Requirement: Library

The library SHALL show every show as a picture with its title and either its category and "subtitled of all" episodes, or its state. It SHALL be filterable by title, category and state, with a count on each state: All, Subtitled, No subtitles, Norway only, Expired, Upcoming, Ignored. "All" excludes ignored shows. Shows that are not searchable SHALL have grey pictures.

#### Scenario: Norway only
- **WHEN** the operator chooses "Norway only"
- **THEN** exactly the shows in that state are listed, as many as its count says

### Requirement: Show page

A show SHALL have its own page with picture, description, category, years, original title if it has one, and its seasons, newest first. Each episode SHALL show its state, number or date, a line from it (or its state if it has no subtitles), its length and its number of lines. The page SHALL offer "Search this show" when it has lines, "Open at NRK", and "Ignore" or "Stop ignoring".

#### Scenario: Reading a transcript
- **WHEN** the operator opens a subtitled episode
- **THEN** its transcript opens over the page and Esc closes it

#### Scenario: Trying a blocked show
- **WHEN** the operator presses "Open at NRK" on a Norway-only show
- **THEN** NRK opens in the browser, so the operator can see what it says there

#### Scenario: Check again
- **WHEN** the operator presses "Check again" on an episode without subtitles
- **THEN** the button reads "Checking" and then the result, such as "Still none"; if subtitles exist now, the episode becomes subtitled in place

### Requirement: Crawler page

The page SHALL show the number of finished programmes as its headline, the total, the programme in progress, Pause or Resume, "Check for new", the speed with the time left, and below them the history and the time of the next check. The numbers SHALL update by themselves.

#### Scenario: Live numbers
- **WHEN** a crawl runs while the page is open
- **THEN** the headline number, the programme in progress and the time left change without a reload

### Requirement: Crawl progress is visible everywhere

The navigation SHALL show the percentage on every page while a crawl is unfinished, and the mill in the logo SHALL turn while the crawler works.

#### Scenario: Paused
- **WHEN** the crawl is paused
- **THEN** the mill stands still and the percentage stays

### Requirement: The map of the crawl

The crawler page SHALL show a count per state, and one row per category in download order with one square per 100 programmes coloured by state. Choosing a state SHALL highlight its squares.

#### Scenario: Highlight
- **WHEN** the operator chooses "Norway only"
- **THEN** its squares keep their colour and all others fade; choosing it again restores them

#### Scenario: Colours match the counts
- **WHEN** 60% of a category's finished programmes are subtitled
- **THEN** 60% of its finished squares have that colour, to the nearest square

### Requirement: Settings

Settings SHALL offer exactly the mockup's options and store each change at once, without a save button:
- **Results:** one per show or every line; default sort; how early NRK opens.
- **Crawler:** nightly check and its time; speed; fetch new subtitles again after a week; recheck Norway-only shows every month.
- **Ignored:** each ignored show and episode with "Restore".
- **Backup:** size, number of files, date, and "Back up now".

#### Scenario: Restore from settings
- **WHEN** the operator presses "Restore" on an ignored show
- **THEN** it leaves the list and its lines are found by the next search

### Requirement: Category lists in settings

Settings SHALL show two category lists, "Order in results" and "Order of download", each with a switch per category, reordered by dragging or with the arrow keys. Neither list SHALL affect the other.

#### Scenario: Two independent lists
- **WHEN** the operator drags News to the top of "Order in results"
- **THEN** "Order of download" is unchanged, and the next search lists News first among equal matches

#### Scenario: On another device
- **WHEN** a setting is changed on the desktop and kvern is opened on the phone
- **THEN** the phone uses the changed setting

### Requirement: Problems are said in one line

With the database down, the crawler stopped, or nothing downloaded yet, every page SHALL still load, say what is unavailable in one line, and recover without a reload.

#### Scenario: Database down
- **WHEN** the database stops while the search page is open
- **THEN** the page says that search is unavailable, and searching works again once the database is back
