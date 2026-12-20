## Why

Two unrelated-looking complaints from live use of `mjolnir-builder`, grouped
because both land in the same service and the same operator session (batch
`refurbishing-fixes`, package "Mjolnir builder & gate fixes").

**The Audio page cannot be operated.** "Measure existing cards" fires one
request that downloads every card's blob and runs `ffmpeg` over each one, with
no spinner, no progress and no disabled button. The operator clicked it, saw a
pending request and nothing else, and concluded the feature was broken. It was
not broken — it was silent for minutes. Worse, once a lift has been applied
there is no record of it: `card_slots` keeps only the *current* published audio
state, overwritten on every publish, so "did the rule already run, and on what?"
has no answer anywhere in the UI.

**The projected card carries noise the operator does not want on the phone.**
Six concrete refinements to word/expression projection, settled against
`mockups/card-projection-refine.html` — every example after the first, the verb
participle block, empty senses, uncapitalised sentences, the `samlet/samla`
alternative-form pair, and the full en/de definition lists are all content the
operator reads past rather than reads.

## What Changes

**Audio page (`/builder/audio`)**

- The retrospective pass streams progress: the button disables, a determinate
  bar and a live count (`Measuring 143 of 1204 cards…`) run while it works, and
  the results table renders when it completes.
- A persistent `sha256 → LUFS` measurement cache. A content-addressed blob's
  loudness cannot change, so each blob is measured exactly once, ever. The first
  pass stays slow; every later pass is near-instant and reports its cache hit
  rate.
- The results table's `▶ before` becomes `▶ original` and plays stabbur's
  untouched source recording rather than the currently-published clip — so a
  lift that already ran can still be heard against what it came from.
- **New**: an append-only **audio change log**, one entry per card per time the
  loudness rule actually changed that card's clip. Grouped by build, newest
  first, each entry carrying before/after loudness, gain, and playback of both
  the original and the published clip. Lifts only — first-time audio publishes
  and re-trims are not logged. The log **starts empty**; past lifts are
  deliberately not backfilled.

**Projection (`builder/src/projector.js`)**

- Each sense renders only its **first** example on the X face.
- The verb **participle block is removed** from the X face entirely. The
  presens/preteritum/perfektum lines on the N face are unaffected.
- A sense with **neither an nb definition nor any example** is dropped from both
  the E and X faces, and the survivors **renumber contiguously** — E and X
  renumber identically, so a sense's number is the same on both faces.
- Every nb example sentence is rendered with a **leading capital and a trailing
  period**, unless it already ends in `.`, `!` or `?`.
- **`-et`/`-a` collapse**, in the `preteritum` and `perfektum` slots only:
  `samlet/samla` renders `samlet(-a)`, `har samlet/har samla` renders
  `har samlet(-a)`, and the `-a` form is detected whichever side of the `/` it
  is stored on. No other inflection slot is touched.
- A sense's **en and de definition lists truncate to their first value** on the
  X paragraph header. The nb list on the E face is not truncated.

**Dropped from this package** (operator decision, recorded in the batch
manifest): a "cards changed in stabbur since publish" listing. The data already
exists as `forecast.wouldUpdate`; the operator does not want a second editor
view for it.

## Capabilities

### New Capabilities
- `audio-change-log`: the append-only record of every loudness lift the builder
  has published, and how the operator reads and auditions it.

### Modified Capabilities
- `card-audio-loudness`: the retrospective pass gains observable progress and a
  measurement cache, and the "hear the difference" control is redefined to play
  the stored source recording rather than the published clip.
- `builder-pipeline`: the word/expression E and X face requirements change
  (one example per sense, empty senses dropped and renumbered, sentence
  capitalisation, en/de truncation), and the N face requirement gains the
  `-et`/`-a` collapse while the X face loses the participle table.

## Impact

- `builder/src/projector.js` — all six projection refinements; the only consumer
  of the inflection slots, so the collapse is fully contained there. Applies to
  a word's `variants` too, since their forms render through the same helper.
- `builder/src/audioRetrospective.js`, `builder/src/audioSnapshot.js` — progress
  reporting and the loudness cache.
- `builder/src/server.js` — the Audio page body, the measure endpoint's
  streaming response, the change-log panel and its API.
- `builder/src/mint.js` — writes a change-log entry when a lift actually changes
  a card's published hash.
- `postgres/` schema owned by builder — one new cache table and one new
  append-only log table.
- `builder/test/projector.test.js` and the audio tests — existing expectations
  for the participle block, multi-example senses and untruncated definitions all
  change.
- **Operator-visible corpus churn**: changing the projector rewrites the content
  of every already-minted word and expression card. The first publish after this
  ships a content update for essentially the whole lexic corpus to the device.
  Correct and intended, but large — it belongs in the batch's operator
  checklist.
- **Not touched**: the device plane. Card content flows through the existing
  publish path; the OTA contract, the manifest format and the blob endpoints are
  unchanged.
