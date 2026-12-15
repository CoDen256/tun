# Acceptance: builder-audio-and-publish-fixes

Setup: dev compose with stabbur, smia and the mjolnir services running, the
builder reachable at `/builder/`. stabbur holds ready, audio-carrying notes
including at least one whose blob measures below −24 LUFS and one above −14
(seed them if the dev corpus has drifted; `mjolnir/data/blob/` held examples of
both on 2026-12-15). At least one dev publish has already completed, so
`card_slots`/`card_content` are populated.

Every criterion below is observed in the running UI, in the run log, or by
measuring a file the publish actually wrote — never by reading source.

"Measure X" means `ffmpeg -nostats -i X -af ebur128=framelog=quiet -f null -`
and reading the `Integrated loudness: I:` value.

## AP1 — a publish needs a real change

- **AP-01** With no stabbur edits since the last successful publish, trigger a
  scheduled tick. No new `build_jobs` row appears, the Ship strips page's
  totals are unchanged, and no new bundle is published.
- **AP-02** Edit one ready note already minted (change a sense's text so its
  card content would differ), then trigger a scheduled tick. A build job runs
  and a publish completes. Opening that card's occurrence in the Ship strips
  drawer shows the content-rewritten marker.
- **AP-03** Mark a new note ready so a deck has a newly-eligible note, then
  trigger a scheduled tick. A build job runs and a publish completes.
- **AP-04** Simulate the 2026-10-26 regression: with minted content present and
  the last publish recorded as failed/unshipped, trigger a scheduled tick. A
  build job runs and a publish is attempted — the run does NOT skip. (This
  criterion fails if the only trigger implemented is "something changed".)
- **AP-05** Press **Publish now** with nothing changed at all. The pipeline
  runs and a build job is created — an explicit request is never skipped.

## AP2 — the no-op tick is visible

- **AP-06** After the AP-01 tick, the Run log page shows an entry for that tick
  stating that nothing changed and nothing was published, with its time.
- **AP-07** That entry does not open as a build job with phases, content or an
  outcome — it is a line, not a build.
- **AP-08** Run three no-op ticks. Three entries appear; the Ship strips totals
  are identical before and after all three.

## AP6 — one bad blob never fails the publish

- **AP-09** Place a deliberately corrupt file in the blob store under a valid
  `sha256` name referenced by one ready note (e.g. 200 bytes of zeros), with at
  least three other healthy audio notes also eligible. Run a publish. **The
  publish completes**, the other three cards are minted, and the run log
  records that the one clip could not be probed. Before this change the run
  aborted.
- **AP-10** The corrupt-blob card still appears in the bundle rather than being
  silently dropped from the run.

## AP3 — the loudness rule

- **AP-11** On `/builder/audio`, the rule shows four editable values defaulting
  to: lift floor −24 LUFS, target −19 LUFS, max gain +12 dB, silence floor
  −40 LUFS. Change the target to −17, save, and reload the page: −17 persists.
- **AP-12** With the rule at its defaults, run a publish over a note whose
  trimmed clip measures below −24. Measure the file the publish wrote into
  `mjolnir/data/blob/` for that card: it reads within 1.0 LUFS of −19.0, and
  the file's name (its hash) differs from the note's `audio_blob` value.
- **AP-13** Fetch that note's blob from stabbur (`GET /blob/<audio_blob>`) and
  measure it: it is **unchanged** at its original loudness. The canonical
  recording was not modified.
- **AP-14** Run a publish over a note whose clip measures above −24 (e.g. −13).
  The file the publish wrote measures within 1.0 LUFS of its original — it was
  not lifted, and not pulled down toward the target.
- **AP-15** Set the lift floor to −19 and republish the AP-14 note. Now it IS
  adjusted toward −19. (This proves the floor is the only thing deciding, and
  that widening it later needs no code change.)
- **AP-16** Take a note whose clip measures around −38 (below the −40 floor
  only after the gain cap matters) — set the silence floor to −30 and
  republish. The clip is NOT lifted, and the run log / Audio page reports it as
  too quiet rather than silently skipping it.
- **AP-17** Set max gain to +3 dB and republish an AP-12-style clip measuring
  −26.6. The result measures about −23.6, not −19.0 — the cap held.
- **AP-18** Publish the same unchanged note twice in a row with the same rule.
  The resulting audio hash is **identical** both times (the lift re-derives
  from the original, it does not compound), and by AP-01 the second scheduled
  tick publishes nothing at all.
- **AP-19** Take a note with `audio_sel_ms` set to a sub-range whose loudness
  differs from the whole recording's by more than 4 LUFS. After publishing,
  the decision and the result match the **trimmed** range's loudness, not the
  whole recording's.

## AP4 — the Audio page and the retrospective pass

- **AP-20** The builder's rail shows an `Audio` entry alongside Ship strips,
  Schedule and Run log; opening it lands on the rule and the retrospective
  pass on one page. The Schedule page is unchanged.
- **AP-21** Press **Measure existing cards**. A listing appears naming each
  card the rule would lift, with its card id, note text, current loudness, the
  gain, and the resulting loudness. Nothing has been written: re-measuring the
  blob files on disk shows them unchanged.
- **AP-22** The same screen separately accounts for cards that will NOT change,
  distinguishing "already in range" from "below the silence floor". The counts
  in the two listings plus the changed count equal the number of cards with
  audio.
- **AP-23** Press a row's **before** and then its **after**. Both play audible
  audio and the second is perceptibly louder. Measuring the blob files on disk
  afterwards shows them still unchanged — playing applied nothing.
- **AP-24** Navigate away without confirming, return, and re-measure: the same
  cards are listed, and no card's audio file on disk has changed.
- **AP-25** Press **Apply**. Exactly the listed cards' audio is lifted —
  measure each listed card's new file and each unlisted card's file to confirm
  the unlisted ones are byte-identical to before.
- **AP-26** The Apply confirmation states that the affected clips will be
  re-downloaded by the device on its next pull, naming the count.
- **AP-27** Immediately re-measure after applying: the listing now reports zero
  cards to change (they are all in range).

## AP5 — visibility on the ship strips

- **AP-28** After a publish that lifted one card's audio without changing its
  text, open Ship strips. That card's occurrence cell carries the audio marker
  and **not** the content-rewritten marker, and the two markers are
  distinguishable by position and colour.
- **AP-29** Click that occurrence. The drawer's facts list includes an `Audio`
  row giving the loudness before and after and the gain applied, and states the
  clip's file changed so the device will re-download it.
- **AP-30** Click an occurrence whose audio was measured but not lifted. The
  drawer reports its measured loudness and that it was left unchanged — not a
  blank, and not a lift of 0 dB.
- **AP-31** Click an occurrence whose card has no audio at all. The drawer
  reports no loudness; it does not show a placeholder number or `—` where a
  measurement would be.
- **AP-32** After a publish that both rewrote a card's content and lifted its
  audio, that cell carries both markers, each still identifiable.

## Not in this change

- **AP-33** Confirm the excluded item is genuinely already fixed, so it is not
  silently lost: a verb note whose `inflections` is `{}` mints without error
  and its N face shows the headword alone. (Covered by
  `projector-senses-model` PS-02; re-checked here because this package listed
  it.)
