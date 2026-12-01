# Tasks — ore-progress-per-dialect

## 1. Data
- [x] 1.1 Alembic migration: the `pair_resets` table; an index on answers (exercise_id, mode, played_dialect, at).
- [x] 1.2 Recordings availability per (pair, dialect) and per intonation group, from the catalogue's take index.

## 2. Progress computation
- [x] 2.1 Cell state: the last 3 answers after the latest active reset; counted modes per exercise kind; the pair key (including intonation groups and old `pair: null` rows).
- [x] 2.2 Roll-ups: pair, exercise, type and sound per dialect; All dialects over the dialects with recordings; N/A.
- [x] 2.3 API: progress by `dialect`/`all`; cell maps for one exercise; reset and undo endpoints. Unit tests for each spec scenario.

## 3. Rounds
- [x] 3.1 Mixed round selection: unfinished cells with recordings, up to 3× the round length, dialects spread, the played take from the cell's dialect.
- [x] 3.2 A Match-first mode order everywhere.

## 4. UI — implement `mockups/ore-progress-mockup.html` 1-1
- [x] 4.1 Top-bar dialect switcher (with %), synced with Settings.
- [x] 4.2 Home: progress rings per dialect / All, dialect strips in the drawer, the N/A tile state.
- [x] 4.3 Exercise page: pair mode cells, dialect strip, pair detail (single and All), clear → confirm → Undo toast, the N/A fade.
- [x] 4.4 Progress → By dialect (matrix + roll-up card).
- [x] 4.5 Mixed round badge and the summary's "Done" card.

## 5. Verification
- [ ] 5.1 Every criterion in `acceptance.md`, observed in a browser.
