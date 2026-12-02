# ore-best-streak-and-cross-dialect

## Why

Operator feedback after using `ore-progress-per-dialect` (verbatim from the session):
- "[when mixed mode, phone UI, lesson finished] it displays the line of correct/wrong questions way too wide and … shifts the whole layout to the right."
- "the trials of each pair of each exercise also contribute to the overall progress percentage, not only when it's 3/3 … the overall percentage never drops, it just shows the most successful streak of that exercise: 2/3 → 33*2%, and if I drop to 0/3 it stays as 2/3, since it's the best I had."
- "when running in mixed mode … also create pairs across dialects … correctness counts to the dialect I am guessing (the target audio) … it is okay to generate some random pairs out of the pool … (the 3 count — each correct answer counts, a miss does nothing)."

## What Changes

- **A cell holds its best streak, not its current one.** A cell's value is the longest run of correct answers (capped at 3) made after the pair's latest reset. A miss no longer lowers it. A cell is **done** when that best run reached 3, and stays done. *(Reverses "a miss resets the streak" from `ore-progress-per-dialect`.)*
- **Partial credit rolls up.** A cell contributes best ÷ 3 to its pair (was 0 or 1), so one correct answer already moves the pair, exercise, sound, type, dialect and All %. Everything above the pair is still an exact mean rounded once; 100% still only when every cell underneath is done.
- **Mixed rounds also draw cross-dialect pairs.** Some Match trials of a mixed round take the target (X) from one dialect and the reference words (A, B) from another. A random sample of cross pairs is added — never the full dialect × dialect product. Each answer counts only for the dialect of the **target** audio; a miss counts for nothing, as before. The two words of a pair may be heard in different accents on purpose.
- **Phone fix.** The result line of a finished round (`.sum-bar`) must fit the screen however many items the round has (mixed rounds are 3× longer): the grid column shrinks, the boxes shrink, and the numbers hide when they no longer fit.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `ore-progress`: cell value is best streak; roll-up fractions use it; reset zeroes it.
- `ore-trainer`: mixed rounds include cross-dialect trials; the result line fits a phone.

## Impact

`ore/` only: `mastery.py` (cell value, roll-up), the matching JS roll-up in `ui/app.js`, mixed-round building (`mastery.mixed_round`, `mixedCells`), one new nullable answer column (Alembic) for the reference dialect, `ui/app.css`. No backfill: best streak is derived from stored answers, so history immediately re-reads under the new rule. Device plane untouched.

**Ordering:** this change MODIFIES requirements that exist only in the unarchived `ore-progress-per-dialect`. Archive that change first (it has one open task, 5.1), then this one.
