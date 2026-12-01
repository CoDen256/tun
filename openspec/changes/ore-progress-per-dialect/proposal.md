# ore-progress-per-dialect

## Why

Øre (archived `ore-calst-clone`) shows one accuracy figure per exercise and sound, mixing every dialect together. The operator wants progress that means "mastered": tracked separately per dialect, rolled up from modes to pairs to sounds, with mixed speakers showing the whole picture across dialects. The operator's live feedback (batch `shadow-smia-pronunciation`, package *Øre progress per dialect*, verbatim in the manifest):
- "[rehaul] ore progress: … progress saveed per dialect … 100% of a pair is 100% of each of exercise of that pair … ability to clear the progress for a pair."
- "[ux] ore: Match should be before Identify always."
- "[ux] ore: When mixed mode is used i should get much more pairs and much more words than just 10."
- "[idea] ore: … in mixed mode … should influence only the progress of that dialect for that consonant for that pair."

## What Changes

- **Progress becomes per dialect,** built from cells. A cell is (pair, mode, dialect), and it is **done** when the last 3 answers in that cell were all correct; a miss resets the streak.
  - **Counted modes:** Match, Identify and Write it, plus Tone sketch on word-accent and stress pairs. For intonation, a trial group's modes are Focus and Which question?.
  - **Record & compare stays separate** as the Pronunciation score and does not count.
- **Roll-up:**
  - pair % = the share of its counted modes that are done;
  - sound % in a dialect = the average of pair % over every pair the sound occurs in (all exercises, positions and lessons);
  - exercise and type % are averages in the same way;
  - **All dialects** = the average over the dialects that have recordings of that pair or sound. A dialect without recordings is **N/A**: never counted, never shown as 0.
- **Every answer counts only for the dialect actually played,** including in mixed rounds.
- **A dialect switcher** in the top bar, showing the current dialect and its %. "All dialects" is the mixed-speakers mode. Switching re-tints the whole app.
- **Home:**
  - sound rings show progress, not accuracy; the weak dot still comes from accuracy;
  - in All dialects, the drawer shows dialect strips.
- **Exercise page:**
  - per-pair mode cells (a 3-step streak, then ✓);
  - a dialect strip in All dialects;
  - pair detail (last answers per mode, or a modes × dialects matrix);
  - **clear a pair's progress** (⋯ / long-press → confirmation → Undo toast). A reset keeps the answers.
- **Match always comes before Identify,** in lists, mode cards and number keys.
- **Mixed rounds** draw from every unfinished (pair × dialect) cell of the exercise, up to 3× the round length. The summary lists the cells completed.
- **Progress page:** a new **By dialect** view (a dialect × type matrix plus a sound roll-up). The existing views are kept.
- The UI is fixed by `mockups/ore-progress-mockup.html`, implemented 1-1.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `ore-progress`: progress is per dialect, mastery-based and rolled up; pair resets; the By dialect view.
- `ore-trainer`: the dialect switcher, Match-first order, mixed rounds of unfinished cells, and the pair cells, strips and clear action on the exercise page.

## Impact

`ore/` only: the progress computation, a pair-reset store (new table, Alembic migration), the API for progress by dialect / reset / undo, mixed-round selection, and the UI. Stored answers already carry the played dialect, so no backfill is needed. Device plane untouched; no other project touched.
