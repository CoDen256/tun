# Design: builder-audio-and-publish-fixes

Decided with the operator, 2026-12-15, against `mockups/mjolnir-audio.html`.
Item ids (AP1…AP6) are used by `acceptance.md` and `tasks.md`.

## The measurements this change is built on

Taken 2026-12-15 with `ffmpeg -af ebur128`, integrated loudness:

| set | range | centre |
|---|---|---|
| stock Mjølnir clips, 24 of 2867 sampled from `base/smali.mjolnir.merged/res/raw/` | −13.7 … −27.4 LUFS (plus one effectively silent file at −70.0) | median ≈ −19.5 |
| the builder's own blobs, all 10 readable ones in `mjolnir/data/blob/` | −12.8 … −26.6 | clustered −13 … −14 |

Two facts follow, and both shaped the design:

1. **Our cards are typically ~6 dB louder than stock.** The common complaint is
   loudness, not quietness.
2. **Stock is not itself uniform.** There is no single "stock volume" to match
   exactly; −19.5 is the middle of a wide spread.

**The operator was shown both and chose to lift quiet clips only, for now.**
The design therefore makes the floor a *setting*, not a constant: with the
default floor at −24 only the quiet outliers move, and raising it toward −19
later brings loud clips down with no code change and no new design session.
This was explicitly the reason for choosing a configurable rule over a fixed
normalisation pass.

## AP1 — a publish needs a real change

### The constraint that shaped it

`pipeline.js`'s skip condition was widened on 2026-10-26 after a live failure:
a mint committed, the bundle was saved, the publish call failed on a stale
same-buildId collision, and every subsequent run returned `{published:false}`
because it saw nothing newly eligible. The widening to "nothing new AND nothing
ever minted" fixed that by making every run republish.

**That escape hatch must survive.** The repair is not to narrow the condition
back, but to replace "has anything ever been minted?" with "would this run
change what the device receives?".

### The four triggers

A scheduled run publishes when **any** holds:

1. a deck has a newly-eligible note;
2. regenerating an already-minted card yields content differing from the stored
   `card_content` (this is the note-was-edited case);
3. a card's audio resolves to a hash differing from the one last published
   (this is the case AP3's rule introduces, and the reason a rule change
   triggers a publish at all);
4. minted content exists that no successful publish has shipped — **the
   2026-10-26 escape hatch, kept verbatim in intent.**

Trigger 2 is the one that does real work: the pipeline already regenerates all
minted content on every run (`builder-pipeline`: "Every publish regenerates all
existing minted cards' content"), and `cardContent.js` already compares the
regenerated value against what is stored by equality rather than fuzzy diff. So
the comparison the trigger needs is one the pipeline already performs — it is
being consulted earlier, not invented.

An operator-requested publish is unconditional. "Publish now" means publish.

### Why not the alternatives

- *Publish only on newly-eligible notes or a failed previous run* — rejected:
  an edit to a note already on the phone would then wait for an unrelated new
  card. The operator edits notes continuously; this would be felt.
- *Keep running nightly and skip only the OTA step when the bundle is
  byte-identical* — rejected as the weaker half of the same idea: it still
  burns a full regenerate every night, and the bundle carries a build id and
  timestamps, so "byte-identical" is harder to establish than "no card
  changed".

## AP2 — the no-op tick is logged

Making AP1 correct makes most nights silent, which removes the operator's only
evidence that the scheduler is alive. One line per no-op tick restores it.

It is deliberately **not** a `build_jobs` row: the run log's existing contract
is that a build job carries phases and an outcome, and a tick that did nothing
has neither. The entry says when the tick ran and that nothing changed.

## AP3 — the loudness rule

### Where: the builder, after the trim

This was the one genuinely contested placement. stabbur was considered — it
would fix playback for every consumer at once — and rejected on an ordering
argument that is not a preference:

> A clip is trimmed to `audio_sel_ms` **in the builder**. Normalising the whole
> recording in stabbur and then cutting one second out of it measures audio the
> card does not contain.

Measurement must follow the trim, and the trim happens in
`ensureBlobsPresent` (`audioSnapshot.js`). Three further reasons agreed:

- **Non-destructive.** That function already derives trimmed and transcoded
  copies under their own hash and leaves stabbur's canonical blob untouched;
  the lift is the third such derivation, not a new mechanism.
- **Re-derivable.** Changing the target and republishing re-derives from the
  original. Normalising in stabbur would overwrite the real recording, change
  its content hash (so every note's `audio_blob` would have to be rewritten),
  and be unrecoverable if the target turned out wrong.
- **"Stock volume" is a Mjølnir concept.** Only cards on the phone are compared
  against stock audio; stabbur, Øre and hover-translate have no stock.

A lift must always re-derive from the untouched source, never from an existing
lifted copy, or repeated publishes would compound gain.

### The four numbers

| setting | default | meaning |
|---|---|---|
| lift floor | **−24 LUFS** | quieter than this and the clip is lifted |
| target | **−19 LUFS** | what a lifted clip is lifted to; stock's rough median |
| max gain | **+12 dB** | a cap, so a very quiet clip is improved, not blown up |
| silence floor | **−40 LUFS** | below this there is no speech to amplify |

The silence floor is not hypothetical: the stock sample contained a file at
−70.0 LUFS. Without a floor the rule would hand it +50 dB and turn hiss into a
roar. The max gain is the second guard on the same failure.

Clips are short — many under 1.3 s — which is at the edge of where integrated
loudness is reliable. **Builder's judgement:** which measurement ffmpeg filter
and what gating to use for sub-second clips, provided the result is stable
across repeated runs of the same file (an unstable measurement would make a
card's hash flap and trigger a publish every night, defeating AP1).

### No per-note override

The operator initially suggested a per-note "increase the voice" control and
then agreed to drop it: if the rule is correct, a manual dial is a control you
must remember to use on a problem already solved, and it would fight the
automatic pass. **There is deliberately no per-card loudness field.**

## AP4 — the Audio page

A fourth entry in the builder rail, beside Ship strips / Schedule / Run log.
Not folded into Schedule: that page is about when to publish, and overloading
it into a general settings page was offered and declined.

The page carries the rule, then the retrospective pass.

### The retrospective pass

The operator's requirement, in their words, was *"I really want to see what and
where is changed and how"* before anything is applied. So:

1. **Measure** — no writes. Every published card's audio is measured against
   the current rule.
2. **Report** — one row per card that would change: card id, note text, current
   loudness, gain, resulting loudness, and **play buttons for before and
   after**. A second listing accounts for the rest: cards already in range, and
   cards below the silence floor. The second listing matters because a card too
   quiet to rescue needs re-recording, and "skipped" alone would not say so.
3. **Apply** — only on confirmation, and only to the listed cards.

Applying is stated to the operator as causing a re-download of exactly those
clips on the device's next pull.

Scope note: the operator chose **quiet-only, both retrospectively and going
forward** — the same rule governs both, so a card lifted by the retrospective
pass and one lifted at publish time are identical in result.

## AP5 — visibility on the ship strips

The strips already mark "this publish rewrites the card's content" with a
corner dot. Audio is a different kind of change: the device re-downloads a file
while the words stay identical. Conflating them would hide that.

The mockup uses a **second dot in a different corner and colour** (bottom-left,
amber) against the existing top-right accent dot. The operator was offered the
alternative of reusing the single existing marker and chose the two-marker
version.

The occurrence drawer gains an `Audio` row stating the loudness before and
after, the gain, the clip's duration and trim, and why it was lifted — placed
in the existing `<dl class="facts">` list, not as a new section.

## AP6 — the ffprobe guard

`probeDurationMs` is the only `execFileSync` in `audioSnapshot.js` without a
`try`/`catch`; `isMp3` and `decodeDurationMs` both have one, and both document
why in comments that apply verbatim here. The fix is to match them: on failure
return `null`, which the existing caller already handles as "unknown duration —
nothing to clamp against, pass the selection through".

This is a strict reduction in failure modes. No behaviour changes for any blob
that probes successfully.

## What this change does NOT touch

- **The device plane contract** (`docs/11-ota-contract.md`). A lifted clip gets
  a new `sha256` and the audio manifest names it — which is exactly what
  already happens for a trimmed or transcoded clip. No endpoint, header, token
  or cache directive changes.
- **stabbur.** No stored recording, no API, no schema.
- **The projector.** The `inflections: {}` crash listed in this package was
  verified already fixed by `projector-senses-model` and is excluded from this
  change; see `proposal.md`.
