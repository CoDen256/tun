# ore-trainer Specification

## Purpose

Øre's operator-facing trainer: a minimal, self-explanatory UI where the sound map is the navigation and every CALST exercise can be drilled in several listening and speaking modes, on desktop and phone. The accepted mockup (`mockups/ore-mockup.html`) is the visual contract and is implemented 1-1.

## Requirements

### Requirement: The UI is the accepted mockup, minimal and without explanatory copy

Every screen SHALL match `mockups/ore-mockup.html` in layout, components and behaviour. The UI SHALL carry no explanatory sentences, subtitles or helper prose. Mode descriptions live in tooltips, and key hints are faint until hover or focus. Light and dark themes SHALL both be supported, and so SHALL desktop and phone (about 380 px) layouts.

#### Scenario: Home has no prose
- **WHEN** the operator opens `/ore/`
- **THEN** the page shows no greeting, statistic sentence, "continue" card or "drill my weak spots" card, only the charts, the four tiles and the navigation

### Requirement: Home is the sound map

The home page SHALL consist of:
- an IPA vowel chart (a trapezoid, plus diphthongs);
- a consonant chart (place × manner);
- four tiles: Word accent, Stress, Intonation and Clusters.

Each sound is drawn with its accuracy as a ring or tint, a marker when weak, and a dashed outline when unpractised. Clicking a sound or tile SHALL open a drawer listing every exercise it takes part in. The drawer is on the right on desktop and a bottom sheet on phone.
- Clicking the same item again closes the drawer.
- Clicking another item switches its content.
- Esc, × and a click outside close it.

There SHALL be no hover-triggered preview.

#### Scenario: Rapid switching
- **WHEN** the operator clicks ten different vowel symbols in quick succession
- **THEN** the drawer is open and shows the contrasts of the last-clicked symbol

#### Scenario: Toggle
- **WHEN** the operator clicks `yː` twice
- **THEN** the drawer opens on the first click and is closed after the second

#### Scenario: Sound to exercise
- **WHEN** the operator clicks `yː` and then "y: - i:" in the drawer
- **THEN** that exercise's page opens

### Requirement: Search finds exercises by sound or word

⌘K or `/` SHALL open a search palette, full screen on phone, that finds sounds, exercises and words, operable with arrows and Enter.

#### Scenario: By word
- **WHEN** the operator types "bil"
- **THEN** the exercises containing the word `bil` are listed, each showing the word's pair partner

#### Scenario: By sound
- **WHEN** the operator types "y" and picks the sound `yː`
- **THEN** the home drawer for `yː` opens

### Requirement: The exercise page shows the pool, the pairs, the voices and the modes

An exercise page SHALL show:
- the title (large IPA);
- an accuracy ring and trend;
- the modes available for that exercise, with keys 1–n;
- the word pairs, each word playable (with its contour sketch for word-accent and stress words);
- the unpaired words;
- the pool of voices: takes per dialect and voice.

The intonation exercise page SHALL instead show each trial group as a 3×3 grid:
- rows are the questions (playable, with the question's trigger word subtly marked);
- columns are the answer takes (header shows the sentence with that take's stressed word highlighted; playable);
- correct cells are marked wherever the data puts them;
- clicking a cell plays its question and then its take;
- a single trial shows as one row.

#### Scenario: Tonelag pair list
- **WHEN** Tonelag 1C is opened
- **THEN** `bindene` and `bindende` are listed as a pair, each with a play button and its contour sketch

#### Scenario: Intonation grid
- **WHEN** the intonation exercise is opened and the header of the take stressing "katten" is clicked
- **THEN** that take plays, and the cell in the "Sitter hunden på trappa?" row under it is marked correct

### Requirement: Drill modes

A drill SHALL be a short round (default 10 items) that hides the navigation, shows a row of progress pips, and is fully operable by keyboard (Space replays, number keys answer, Enter continues) and by thumb on phone, with the answer targets in the lower half. After each answer it SHALL reveal the dialect and voice that were played. The modes are:

- **Identify:** hear one word and pick it from its pair, or from the whole set if the operator switches to that. Keys 1/2 (or 1–n).
- **Match** (AXB): the first tile shows word A written and plays it, then the second tile shows word B written and plays it, then a third, unlabelled tile (speaker glyph) plays X. Play order is A, B, X. The answers are the two words. The letters A, B and X appear nowhere in the UI.
- **Write it:** hear a word and type it; æ/ø/å buttons are available. A wrong answer shows a letter-by-letter diff and recognises when the pair partner was typed.
- **Tone sketch** (word accent and stress only): hear a word and pick its contour.
- **Record & compare:**
  - The reference plays. For word-accent and stress items, the word's contour sketch is shown along with the reference audio from the start.
  - The operator records, then hears their take and the reference back to back.
  - The operator grades themself with three buttons: ✕ miss, ≈ close, ✓ match (keys 1–3). The grade is stored as a result.
  - The intonation sentences can be practised this way too.
- **Focus** (intonation): hear a question, then pick which of the three takes of the answer fits it (keys 1–3). The question text is hidden until answered. After answering, each take shows its stressed word highlighted, the correct one ✓ and a wrong pick ✕, and the question and all takes stay replayable.
- **Which question?** (intonation): hear one take of an answer, then pick which of its group's questions it answers. The questions are shown as playable cards. After answering, the matching question is ✓ and the stressed word is highlighted.

#### Scenario: Match play order and labels
- **WHEN** a Match item on `ski`/`sky` starts
- **THEN** the tile labelled "ski" plays and lights first, then the tile labelled "sky", then the unlabelled tile
- **AND** the answer buttons read "ski" and "sky", and no "A", "B" or "X" label is visible anywhere

#### Scenario: Identify feedback
- **WHEN** the operator answers an Identify item on `vin`/`vinn` wrongly
- **THEN** a ✕ verdict shows the played word and the wrong pick, both words are replayable, and the dialect and voice played are shown

#### Scenario: Record & compare grading
- **WHEN** a Record & compare item on `bindene` is opened
- **THEN** the tone-1 contour is visible next to the reference before anything is recorded, and no grade buttons are shown
- **WHEN** the operator records and stops
- **THEN** the three grade buttons appear, and pressing 3 stores a "match" and advances to the next item

#### Scenario: Focus
- **WHEN** a Focus item for "Løper jenta i skogen?" is answered by picking the take stressing "går"
- **THEN** that take is marked ✓, the other two show "jenta" and "skogen" highlighted, and the question text is revealed

#### Scenario: Which question?
- **WHEN** the take of "Nei, katten sitter på trappa." stressing "trappa" plays and the operator picks "Sitter katten på stolen?"
- **THEN** that question is marked ✓ and "trappa" is highlighted in the answer

### Requirement: Contour sketches after every answer in word-accent and stress drills

In every mode on a word-accent or stress exercise, the feedback after an answer SHALL show the contour sketch and a play button for each word involved in the item:
- Identify (pair): both words.
- Match: both words.
- Write it: the target word and its pair partner (both with audio and contour).
- Identify (whole set): the played word, plus the wrong pick if missed.

Each sketch plays its word when tapped. Contour sketches are smooth drawn curves, never ASCII. Sound-contrast and cluster drills show no sketches.

#### Scenario: Write it on a tonelag pair
- **WHEN** a Write it item on `bindene` is answered
- **THEN** the feedback shows `bindene` and `bindende`, each with a play button and its contour sketch

#### Scenario: Identify on a contrast pair
- **WHEN** an Identify item on `ski`/`sky` is answered
- **THEN** no contour sketch is shown

### Requirement: Round summary

At the end of a round the summary SHALL show:
- a score ring and the change against the operator's average;
- a per-item result bar;
- the missed items, each with replay of both words;
- "Drill misses again" (M) and "New round" (Enter).

For Record & compare, it shows counts per grade and every word with its grade and a replay.

#### Scenario: Misses again
- **WHEN** a round ends with three misses and the operator presses M
- **THEN** a new round starts containing exactly those three items

### Requirement: Settings

Settings SHALL offer:
- the dialect, one of the 8 as cards, defaulting to Oslo; picking one plays a sample;
- a "mixed speakers" switch;
- autoplay of each new item;
- round length 5 / 10 / 20;
- theme.

Settings SHALL persist server-side, so phone and desktop share them.

#### Scenario: Settings follow the operator
- **WHEN** round length is set to 5 on desktop and a drill is started on the phone
- **THEN** the round has 5 items

### Requirement: Audio failures are visible

If a take cannot be played, the drill SHALL show an inline error card with Retry and Skip. Audio blocked by the browser's autoplay policy SHALL show a "tap to play" prompt. Neither may fail silently.

#### Scenario: Missing file
- **WHEN** a take's file is missing on disk and its item is played
- **THEN** the error card appears, and Skip moves to the next item without recording a result

### Requirement: Dialect switcher

The top bar SHALL show the current dialect and its overall %. It SHALL open a menu with "All dialects" plus the 8 dialects, each with its %. Choosing an entry SHALL switch the whole app (home, exercise pages, Progress) to that dialect's progress and take selection. "All dialects" is the mixed-speakers mode, and the Settings switch and the menu stay in sync.

#### Scenario: Switch
- **WHEN** the operator picks Bergen in the top-bar menu
- **THEN** the pill shows Bergen and its %, Settings shows Bergen selected, and the next drill plays Bergen takes

### Requirement: Pair progress on the exercise page

Each pair row SHALL show one cell per counted mode: a 3-step streak, then ✓ when done. In All dialects, the row shows how many dialects each mode is done in, plus an 8-segment dialect strip (filled per %, solid when done, hatched N/A). A pair with no recordings in the current dialect SHALL fade and show N/A.

Tapping a pair opens its detail:
- in one dialect, each mode's recent answers and n/3;
- in All dialects, a modes × dialects matrix.

The row SHALL offer "Clear progress" (⋯, or long-press on phone), with a confirmation, then a toast offering Undo.

#### Scenario: Clear with confirmation
- **WHEN** the operator chooses Clear progress on ski/sky and confirms
- **THEN** the row's cells empty, a toast with Undo appears, and pressing Undo restores them

### Requirement: Match comes before Identify

Wherever modes are listed (exercise mode cards, pair cells, pair detail, number keys), Match SHALL come before Identify.

#### Scenario: Keys
- **WHEN** a contrast exercise page is open and key 1 is pressed
- **THEN** a Match round starts

### Requirement: Mixed rounds draw unfinished pair × dialect cells

In All dialects mode, a round SHALL be drawn from every unfinished (pair × dialect) cell of the chosen exercise and mode, up to 3× the round length. A cell is unfinished when it is not done and has recordings. The round SHALL show that it is mixed and its size. Each answer counts only for the dialect played. The summary SHALL list the cells that became done in the round and how many are left.

#### Scenario: Longer, varied round
- **WHEN** a mixed Match round is started on "y: - i:" with round length 10 and no progress
- **THEN** the round has 30 items (not 10), covering all 10 of the exercise's pairs and at least 3 dialects (a contrast exercise holds 10 pairs; the extra variety is pair × dialect)

#### Scenario: Only unfinished cells
- **WHEN** ski/sky Match is done in every dialect that has recordings
- **THEN** a mixed Match round on that exercise contains no ski/sky item

### Requirement: Øre is installable on the phone as a web app

Øre SHALL be installable from the phone's browser as a standalone web app, in the same way as shadow and stabbur:
- a web app manifest scoped to `/ore/`, with name "Øre", the ear icon in the sizes the platform needs, `display: standalone`, and theme colours matching the UI;
- a service worker registered at the `/ore/` scope;
- apple-touch-icon and the iOS meta tags.

Added by the operator during build (2026-11-30). The installed app opens on the home page with no browser chrome. Audio and results go to the server as usual; no offline mode beyond what the platform requires for installability.

#### Scenario: Install prompt
- **WHEN** `/ore/` is opened in Chrome on Android (or in Chrome devtools' Application panel)
- **THEN** the manifest is valid and installable, its name is "Øre", its start URL and scope are `/ore/`, and its icon is the ear disc

#### Scenario: Launch
- **WHEN** the installed app is launched
- **THEN** it opens the Øre home page in standalone mode
