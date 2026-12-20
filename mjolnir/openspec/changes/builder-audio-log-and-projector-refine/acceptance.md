# Acceptance criteria — builder-audio-log-and-projector-refine

Batch `refurbishing-fixes`, package "Mjolnir builder & gate fixes"
(backlog items 2 and 5). Designed with the operator 2026-12-20 against
`mockups/card-projection-refine.html` and
`mockups/builder-audio-progress-log.html`.

**How these are verified.** Every criterion below is an observed end state in
the running dev stack — the builder UI through claude-in-chrome, or a
projected card's HTML read back out of the running service. Reading the source
and concluding it must work is NOT verification. A criterion passes only when
the described state was actually seen.

**Setup assumed by the audio criteria.** A dev builder with a corpus large
enough that a cold measure pass takes more than a few seconds, containing at
least one card whose clip is below the lift floor, one already in range, and
one below the silence floor.

---

## Item 5 — projection refinements

Verified by projecting notes through the running builder and reading the
resulting `N`, `E` and `X` HTML (the card-preview popup, the ship-strip
drawer, or the stored `card_content` row — any of them shows the real
projected faces).

- **PR-01** A note whose sense has examples with `nb` texts
  `han samler på frimerker`, `vi samlet inn penger` and `de samles hver
  fredag` projects an X paragraph containing exactly ONE sentence. The second
  and third texts appear nowhere in X.

- **PR-02** That sentence reads `Han samler på frimerker.` — leading capital,
  trailing period.

- **PR-03** A sense whose first example's `nb` text is already
  `Samler du på frimerker?` projects it unchanged — still one `?`, no
  appended `.`, no double terminator.

- **PR-04** A verb note carrying `presens_partisipp` and
  `perfektum_partisipp` projects an X face containing NEITHER form, and
  containing no `pres. part.` / `perf. part.` label text. The same note's N
  face still shows its presens, preteritum and perfektum lines.

- **PR-05** A verb note with `preteritum: "samlet/samla"` and
  `perfektum: "har samlet/har samla"` projects N form lines reading exactly
  `samlet(-a)` and `har samlet(-a)`. The strings `samla` and `har samla` do
  not appear anywhere on the card, and `har` appears once per line.

- **PR-06** The same note with those slots stored in the other order
  (`samla/samlet`, `har samla/har samlet`) projects the IDENTICAL N face as
  PR-05.

- **PR-07** A verb note with `presens: "samlet/samla"` projects N showing
  `samlet/samla` verbatim — the collapse did not reach a slot it must not
  touch.

- **PR-08** A note whose `preteritum` is `fór/farte` (not an `-et`/`-a` pair)
  projects N showing `fór/farte` verbatim.

- **PR-09** A word note with a `variants` entry whose own `preteritum` is
  `samlet/samla` shows `samlet(-a)` in the variants block on X — the collapse
  reaches variant forms.

- **PR-10** A note with three senses, the second having neither a Norwegian
  definition nor any example, projects an E face with exactly TWO numbered
  lines, numbered `1.` and `2.` The content of the original third sense
  appears on the line numbered `2.`

- **PR-11** For that same note, the X paragraph derived from the original
  third sense is numbered `2.` — the same number it carries on E. No X
  paragraph is numbered `3.`

- **PR-12** A sense with examples but NO Norwegian definition is still
  present: its E line shows `—` and keeps its number, and its X paragraph
  carries that same number.

- **PR-13** A sense with definition `{nb: ["stor","diger"], en: ["big",
  "large","great"], de: ["groß","riesig"]}` and an example projects an X
  paragraph header of exactly `big / groß`. The strings `large`, `great` and
  `riesig` appear nowhere on the card.

- **PR-14** That same sense's E line shows `1. stor / diger` — the Norwegian
  list is NOT truncated.

- **PR-15** Running the full `mjolnir/builder` test suite is green, with the
  projector tests updated to the new expectations rather than skipped,
  loosened, or deleted.

## Item 2a — the measure pass is operable

- **AU-01** With the Audio page open, clicking **Measure existing cards**
  disables that button immediately — it cannot be clicked a second time while
  the pass runs.

- **AU-02** While the pass runs, a progress readout is visible showing a
  count of measured cards out of the total, and the count observed
  mid-pass is NEITHER `0` NOR the total. (This is the criterion that
  distinguishes a real stream from a response that buffers and then reports
  "done" — a reported `0 of N` or an instant jump to `N of N` is a FAILURE,
  not a pass.)

- **AU-03** A progress bar advances visibly between two observations taken
  during the same pass.

- **AU-04** The pass completes on its own and renders the results table —
  card, note text, current loudness, gain, resulting loudness — without the
  page being reloaded.

- **AU-05** Running the pass a SECOND time, with no publish in between,
  produces the same `changed` and `unchanged` counts as the first, and
  completes in visibly less time.

- **AU-06** After that second pass, the summary reports that most cards came
  from stored measurements and few or none were measured afresh.

- **AU-07** Editing the loudness rule (e.g. moving the lift floor) and
  measuring again still reports a high cache-reuse count — the measurements
  survived the rule change — while the set of cards reported as changing is
  different from before.

- **AU-08** A blob whose loudness cannot be measured is reported as such, and
  is measured again (not served from cache as permanently unmeasurable) on
  the next pass.

## Item 2b — originals and the change log

- **AU-09** In the results table the first playback control is labelled
  **original** (not "before"), and clicking it on a card whose audio a
  previous publish already lifted plays the UNTOUCHED stabbur recording —
  audibly quieter than what the **after** control plays for the same row.

- **AU-10** The sha the **original** control requests from
  `/builder/api/audio/blob` equals that card's `card_slots.audio_sha256`,
  not its `published_audio_sha256`.

- **AU-11** On a builder whose lift log has no rows, the Audio page's change
  log panel shows an explanatory empty state — naming that nothing has been
  lifted since the log began and pointing at the pass above — and NOT an
  empty table with headers.

- **AU-12** After running a publish that lifts at least one card, the change
  log panel shows that build as the topmost group, naming the build id, when
  it ran, and how many cards it lifted.

- **AU-13** Each entry under that group names the card, recognisable note
  text, and its loudness before, gain applied, and loudness after — and those
  values match what the measure pass predicted for that card before the
  publish.

- **AU-14** Each entry offers playback of both the original and the published
  clip, and both play. The published clip is audibly louder.

- **AU-15** Publishing a card with audio for the FIRST time, where the rule
  leaves it untouched, adds NO entry to the log.

- **AU-16** Changing a note's trim selection on stabbur and publishing — with
  the loudness rule performing no lift on that card — adds NO entry to the
  log.

- **AU-17** Running the read-only measure pass adds NO entry to the log, no
  matter how many cards it reports as changing.

- **AU-18** Lifting the same card a second time (by lowering the target and
  re-applying) adds a SECOND entry for that card. The first entry is still
  present, under its own earlier build, with its original values unchanged.

- **AU-19** The log contains no entries dated before the first publish that
  ran after this change was deployed — past lifts were not backfilled or
  invented from current card state.

## Cross-cutting

- **XC-01** The first forecast after the projector change reports a very
  large `wouldUpdate` set (essentially every word and expression card). This
  is the expected outcome and must be recorded in the batch's
  `OPERATOR-CHECKLIST.md`, not treated as a defect.

- **XC-02** No file under `mjolnir/bin/`, no OTA endpoint, no manifest format
  and no device-plane token was modified by this change.

- **XC-03** `bin/check-standards.sh` passes.

- **XC-04** The shipped projector behaviour that the main spec previously
  described wrongly — E Norwegian-only and plain-`<div>` wrapped, the italic
  en/de header on X, variants as centred blocks — is UNCHANGED by this work.
  The spec was corrected to match it; the code was not reverted to match the
  spec.
