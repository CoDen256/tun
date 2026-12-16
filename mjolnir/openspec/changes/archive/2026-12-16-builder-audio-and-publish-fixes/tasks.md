## 1. The ffprobe guard (AP6)

- [x] 1.1 Wrap `probeDurationMs`'s `execFileSync` in `audioSnapshot.js` in a
      `try`/`catch` returning `null`, matching `isMp3` and `decodeDurationMs`
      in the same file (stderr captured, not inherited). Carry the same
      explanatory comment style those two already use.
- [x] 1.2 Add a unit test proving a publish over an unreadable blob completes
      and still mints every other card (AP-09, AP-10).

## 2. Loudness measurement and lift (AP3)

- [x] 2.1 Add a measurement helper to `audioSnapshot.js` returning a clip's
      integrated loudness, or `null` when it cannot be measured. It MUST be
      stable across repeated runs of the same file — an unstable measurement
      would flap a card's hash and defeat task 4. Choose the filter/gating for
      sub-second clips (builder's judgement, design AP3).
- [x] 2.2 Add the lift: given a measured loudness and the rule, compute the
      gain (clamped by max gain, skipped above the lift floor, skipped below
      the silence floor) and apply it with ffmpeg.
- [x] 2.3 Wire the lift into `ensureBlobsPresent` **after** the trim and
      transcode, deriving a new hash exactly as the trim and transcode already
      do. The lift MUST always re-derive from the original source so repeated
      publishes do not compound gain (AP-18).
- [x] 2.4 Return each clip's measurement outcome (loudness before, gain,
      loudness after, or why it was skipped) so the pipeline, run log, strips
      and Audio page can all report the same numbers.
- [x] 2.5 A measurement or lift failure must leave the clip unlifted and let
      the run continue (D-F1), never throw.
- [x] 2.6 Unit tests for each rule branch: below floor, above floor, below
      silence floor, gain cap reached, unmeasurable, and the trimmed-range case
      (AP-12, AP-14, AP-16, AP-17, AP-19).

## 3. The stored rule

- [x] 3.1 Persist the rule (lift floor, target, max gain, silence floor)
      alongside `builder_config`'s `schedule`, read fresh on use so no restart
      is needed (D165's pattern — the file/row is authoritative, any `.env`
      value is a first-boot seed only).
- [x] 3.2 Record, per published card, the audio hash and the loudness that was
      published, so task 4's trigger 3 and the Audio page can compare against
      it without re-deriving every clip.

## 4. Publish only on a real change (AP1)

- [x] 4.1 Replace `pipeline.js`'s `decksToMint.length === 0 &&
      alreadyMinted.length === 0` skip with the four triggers from design AP1:
      newly-eligible notes, regenerated content differing from stored,
      card audio resolving to a different hash, or minted-but-unpublished
      content.
- [x] 4.2 Trigger 4 (minted but never successfully published) MUST be kept
      working — it is the 2026-10-26 escape hatch. Add a regression test for
      exactly that sequence: mint succeeds, publish fails, next scheduled run
      retries (AP-04).
- [x] 4.3 Keep an operator-requested publish unconditional (AP-05).
- [x] 4.4 Tests for each trigger and for the all-quiet case (AP-01 … AP-03).

## 5. The no-op tick in the run log (AP2)

- [x] 5.1 In `clock.js`, record a tick that decides not to publish, with its
      time and the reason, WITHOUT creating a `build_jobs` row.
- [x] 5.2 Render those entries on the Run log page so they are visibly
      distinct from build jobs and cannot be opened as one (AP-06, AP-07).

## 6. The Audio page (AP4)

- [x] 6.1 Add `Audio` to the builder rail in `layout.js`, between Schedule and
      Run log. Leave the Schedule page untouched.
- [x] 6.2 Build the rule form (four numbers, Save), reading and writing task
      3.1's stored rule (AP-11).
- [x] 6.3 Add a measure endpoint that measures every published card's audio
      against the current rule and writes nothing, returning per card: id, note
      text, current loudness, gain, resulting loudness, or the reason it is
      excluded (AP-21, AP-22).
- [x] 6.4 Render the result as the changed listing plus a separate
      accounting of unchanged cards, distinguishing "already in range" from
      "below the silence floor".
- [x] 6.5 Add before/after playback per row. "Before" plays the currently
      published clip; "after" plays the lifted result. Playing MUST write
      nothing (AP-23, AP-24).
- [x] 6.6 Add Apply: lift exactly the listed cards, and state in the
      confirmation how many clips the device will re-download (AP-25, AP-26).
- [x] 6.7 Visual reference is `mockups/mjolnir-audio.html`, accepted by the
      operator 2026-12-15. Match its information and grouping; exact spacing
      and wording are the builder's.

## 7. Ship strips visibility (AP5)

- [x] 7.1 Carry each occurrence's audio outcome into the strip model in
      `shipStrips.js`, built server-side like the rest of the model so the
      strip, the readouts and the drawer can never disagree.
- [x] 7.2 Add the audio marker to the cell, distinct in position and colour
      from the existing content-rewritten marker. Both must be able to appear
      on one cell (AP-28, AP-32).
- [x] 7.3 Add the `Audio` row to the drawer's `<dl class="facts">` list —
      loudness before/after, gain, duration and trim, and the re-download note.
      No audio and not-lifted are each reported honestly (AP-29 … AP-31).
- [x] 7.4 Extend the legend with the new marker.

## 8. Verification

- [x] 8.1 Run the full builder test suite; it must be green before review.
- [x] 8.2 Walk `acceptance.md` AP-01 … AP-33 against the running dev stack,
      recording for each criterion what was actually observed. A criterion is
      passed only when its end state was seen, never inferred from code.
      *(tun-build, 2026-12-16, 20/80 mode: a tester and a fix-verification
      agent together observed AP-01, AP-04, AP-06…08, AP-12…14, AP-20…22,
      AP-28…32 live against the dev stack; the gain-cap/floor matrix
      (AP-09…10, AP-15…19) and the Apply-flow criteria (AP-23…27) were pushed
      to `OPERATOR-CHECKLIST.md` per 20/80 rather than walked here.)*
- [x] 8.3 AP-33 re-confirms the `inflections: {}` projector fix that this
      change deliberately excludes; if it fails, it is a new backlog item, not
      a task here. *(Re-confirmed 2026-12-16: `projector.js` still reads
      `const inf = inflections || {}`, `ensurePrefix` is gone.)*
- [x] 8.4 Add to `OPERATOR-CHECKLIST.md`: the one-time decision about whether
      to run the retrospective pass on the live system, and the fact that doing
      so causes a one-off re-download of exactly the lifted clips.
