## Why

Three defects found by earlier reviews and by the operator's own listening were
deliberately left unfixed at the time, and have now been grouped for repair.

1. The builder **publishes every night whether or not anything changed**. The
   skip condition (`pipeline.js`, widened 2026-10-26) only holds when nothing
   has *ever* been minted, so once the first card exists every scheduled run
   regenerates and republishes the whole bundle. The widening was correct — it
   fixed a real deadlock where a mint committed but its publish failed and no
   later run would retry — so the repair has to keep that escape hatch.
2. **One unreadable audio blob fails the entire publish.** `probeDurationMs`
   (`builder/src/audioSnapshot.js`) calls `ffprobe` with no `try`/`catch`,
   unlike every one of its neighbours in the same file. This contradicts D-F1,
   the rule the surrounding code exists to enforce: one bad note must never
   fail the whole publish. Found 2026-11-18, confirmed byte-identical at
   pre-change commit `9ab7a814`, so it is pre-existing.
3. **Card audio loudness is not standardised.** Measured 2026-12-15: the stock
   Mjølnir clips in `base/.../res/raw` run −13.7 to −27.4 LUFS with a median
   around −19.5, while the builder's own blobs cluster at −13 to −14 with
   outliers at −22.9 and −26.6. Nothing in the codebase touches gain. Some
   cards are therefore jarringly loud against stock and a few are inaudible.

This change is batch `stabbur-ui-review`, package `adjustment to new api v2`.
It was designed with the operator on 2026-12-15 against
`mockups/mjolnir-audio.html`.

A fourth item in the package — *"projector throws on a verb note whose
`inflections` is an empty object"* — was **verified already fixed** during the
design session and is not part of this change. `projector.js` now reads
`const inf = inflections || {}` in `formLines`, `ensurePrefix` is gone, and
`projector-senses-model` PS-02 covers it. The package's two hub OTA-pull items
are a separate change in the root `openspec/`, because their spec
(`ota-pull-tracking`) lives there.

## What Changes

- **A publish runs only when something would actually change.** A scheduled
  tick publishes when there are newly-eligible notes, OR an already-minted
  note's regenerated content differs from what is stored, OR the previous run
  left minted content unpublished. A night with no stabbur edits publishes
  nothing.
- **A quiet night is still visible.** A tick that finds nothing writes one line
  to the run log, so a working scheduler is distinguishable from a stopped one.
  Today a no-op run leaves no trace at all.
- **`ffprobe` failure degrades instead of throwing**, matching `isMp3` and
  `decodeDurationMs` in the same file.
- **Card audio is measured and lifted at publish time, after trimming.** A
  global rule (floor, target, max gain, silence floor) decides whether a clip
  is lifted. Only clips quieter than the floor are changed; the default
  settings leave loud clips alone, and raising the floor later brings them into
  range without a code change.
  - The lift happens in `ensureBlobsPresent`, which already derives trimmed and
    transcoded copies under their own hash. **stabbur's stored recording is
    never modified.**
  - Ordering is not a preference: a clip must be measured *after* it is
    trimmed, or the measurement describes audio the card does not contain.
- **A new `Audio` page** in the builder rail holds the rule and a retrospective
  pass over cards already published: measure, show one row per affected card
  with its current loudness, the gain and the result, let the operator hear
  before and after, then apply only on confirmation.
- **The ship strips report a lifted card**: an audio row in the occurrence
  drawer, and a marker on the cell distinct from the existing "card text
  rewritten" marker.

## Capabilities

### New Capabilities

- `card-audio-loudness`: how card audio loudness is measured, when a clip is
  lifted, where the lifted copy lives, and the operator surfaces for the rule
  and for the retrospective pass over already-published cards.

### Modified Capabilities

- `builder-pipeline`: a scheduled publish requires a real change, not merely a
  non-empty bundle; a blob whose duration cannot be probed no longer fails the
  run; audio written into the bundle is loudness-lifted per the rule.
- `builder-run-log`: a scheduled run that publishes nothing is recorded.
- `ship-strips-console`: an occurrence whose audio was lifted is marked on the
  strip and reports its loudness in the drawer.

## Impact

- `mjolnir/builder/src/pipeline.js` — the skip condition and change detection.
- `mjolnir/builder/src/clock.js` — logging a no-op tick.
- `mjolnir/builder/src/audioSnapshot.js` — the `ffprobe` guard and the lift.
- `mjolnir/builder/src/shipStrips.js` — the drawer row and the cell marker.
- `mjolnir/builder/src/server.js`, `layout.js` — the `Audio` page and its API.
- A new persisted setting (alongside `builder_config`'s `schedule`, D165) and a
  record of which card audio has been lifted.
- **Device plane:** a lifted clip gets a new `sha256`, so the audio manifest
  names a new file and the device downloads it. This is the existing,
  contract-preserving behaviour for a trimmed or transcoded blob (`docs/11`);
  no endpoint, header, token or cache directive changes. The retrospective pass
  is the only step that causes this for cards already in the field, and it runs
  only when the operator presses Apply.
- No change to stabbur, to `/blob/<sha256>`'s contract, or to any stored
  recording.
