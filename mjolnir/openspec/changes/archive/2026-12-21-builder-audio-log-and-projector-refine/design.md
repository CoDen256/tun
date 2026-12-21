## Context

`mjolnir-builder`'s Audio page and its note→card projection, both revised in
live use and both found wanting by the operator in batch `refurbishing-fixes`.

Current state that matters:

- **The retrospective pass** (`builder/src/audioRetrospective.js`,
  `measureExistingCards`) is a single `await` chain behind
  `GET /builder/api/audio/measure`. It calls `ensureBlobsPresent` over every
  card with audio, which fetches each blob and shells out to `ffmpeg`
  (`measureLoudnessLufs`, `audioSnapshot.js`) per clip. The page's JS awaits
  one `fetch` and renders nothing until it resolves. There is no spinner, the
  button is not disabled, and the request simply sits pending — which is
  exactly what the operator observed and read as "broken".
- **No measurement is remembered.** Every pass re-derives every clip's
  loudness from scratch, even though the input is content-addressed and
  therefore immutable.
- **No lift history exists.** `recordPublishedAudio` (`builder/src/mint.js`)
  overwrites `card_slots.published_audio_sha256`,
  `published_loudness_before/after`, `published_gain_db`, `audio_lifted` and
  conditionally `audio_changed_at_build` on every publish. A card lifted twice
  retains only the second lift. There is no row anywhere that says "build
  2026-12-18a lifted these 23 cards".
- **Blobs are never deleted.** `/builder/api/audio/blob?sha=` serves any file
  under `<dataDir>/blob/<sha>`, and nothing in the service prunes that
  directory. Both the untouched stabbur source and every derived lifted copy
  remain on disk indefinitely. This is what makes a history log auditionable
  at all, and it is load-bearing for this design.
- **`projector.js` drifted from its spec.** Four hand commits after
  `projector-senses-model` was archived (`e5a90e73b`, `71282870f`,
  `84c69ba00`, `8566d4e5c`) made E Norwegian-only and left-aligned, moved the
  en/de definitions to an italic header on the X paragraph, and turned the
  participle and variant blocks from `flex`/`width` tables into centred
  blocks. `openspec/specs/builder-pipeline/spec.md` still describes the
  pre-drift behaviour.

## Goals / Non-Goals

**Goals:**

- The retrospective pass is observably alive while it runs, and cheap to run
  more than once.
- A lift that has already shipped can be judged by ear, after the fact,
  against the recording it came from.
- The projected word/expression card carries only what the operator wants to
  read on the phone.
- The three projector requirements this change touches end up describing the
  behaviour that actually ships.

**Non-Goals:**

- Any "cards changed in stabbur" listing. Dropped by the operator; the data
  (`forecast.wouldUpdate` + `changedFaces`) already exists and already drives
  the ship-strip markers, and no second view is wanted.
- Backfilling lift history from current `card_slots` state. Explicitly
  declined by the operator — a synthetic entry would assert a build and a
  timestamp the system never recorded.
- Touching the device plane. No OTA contract, manifest format, blob endpoint
  or token changes. Card content flows through the existing publish path.
- Repairing the *other* spec/code drift found in passing (see Open Questions).
- Changing what stabbur stores. The `-et`/`-a` collapse and the sentence
  capitalisation are **presentation only**, applied at projection time; the
  note keeps `samlet/samla` and `han samler på frimerker` exactly as edited.

## Decisions

### D1 — Progress is streamed from the existing request, not moved to a job queue

The measure endpoint keeps its single `GET`, but responds incrementally
(chunked NDJSON or SSE — the builder's choice) with one progress record per
measured card and a final record carrying the full result. The page reads the
stream and advances a determinate bar.

*Alternative considered: make Measure a `build_jobs` row like a publish, with
the Run log timeline and page polling.* Rejected for this change: it is
strictly heavier, it puts a read-only pass into a log whose entries otherwise
all mean "something was published", and the operator's stated need is to watch
it finish, not to close the tab. The pass remains foreground and read-only.

*Consequence to respect:* the response must start flowing immediately, before
any blob work, or the proxy and the browser will both still look idle.

### D2 — The loudness cache is keyed by blob hash and is permanent

A new table maps `sha256 → measured LUFS`. `measureLoudnessLufs` consults it
before shelling out and writes through after. Nothing invalidates it: the
rule changes what is *decided* from a measurement, never the measurement
itself.

A failed/unmeasurable measurement is **not** cached as a value, so a transient
`ffmpeg` failure does not permanently mark a good blob unmeasurable.

This also speeds up real publishes, not just the retrospective pass, since
both go through the same measurement path.

### D3 — The lift log is its own append-only table, not more columns on `card_slots`

`card_slots` holds *current* state by design; a history cannot live there.
A new append-only table takes one row per `(card, build)` lift, carrying the
before/gain/after loudness and **both hashes** — the untouched source and the
published result — so an entry is self-contained and auditionable without
re-deriving anything or depending on the card's present state.

The row is written from `recordPublishedAudio`, inside the same publish
transaction that moves the card's published hash, and only when that function
already determines the hash changed **and** the outcome was a lift. That
single condition is what keeps first-time publishes and re-trims out of the
log without a second comparison that could disagree with the first.

*Alternative considered: log every published-audio change and let the UI
filter.* Rejected by the operator — lifts only.

### D4 — "Original" means stabbur's stored recording, always

In the measure listing, the first playback control is relabelled and
re-sourced: it plays `card_slots.audio_sha256` (the raw source pulled from
stabbur) rather than `published_audio_sha256`. The existing fallback chain
becomes unnecessary — the source hash is always present for a card with
audio, whereas the published hash is not.

This is what makes the no-backfill decision tolerable: even with an empty
log, the operator can select any card and hear source-versus-published. It is
also the smallest possible fix for the complaint "I don't have the originals"
— the originals were never gone.

### D5 — Sense survival is decided once, before either face is built

`projector.js` currently derives E and X independently from the same `senses`
array, each using the array index as the number. With empty senses dropped,
two independent derivations would be two chances to disagree.

So: compute the surviving sense list **once** (a sense survives if it has at
least one Norwegian definition value **or** at least one example with `nb`
text), and build both E and X from that one list, numbering by position in
it. E and X cannot then drift apart.

Note the asymmetry this preserves deliberately: a surviving sense with
examples but no Norwegian definition still renders `—` on E (it has something
to show on X, so its number must exist on E). Only senses with *neither* are
dropped.

### D6 — The `-et`/`-a` collapse is a pure string transform on two slots

Applied in `formLines`, scoped to the `preteritum` and `perfektum` cases
only, so it reaches a variant's forms too (variants render through the same
helper) and reaches nothing else.

The pairing is recognised on the **final word** of each alternative, which is
what makes `har samlet` / `har samla` collapse to `har samlet(-a)` rather
than repeating `har`. Detection is order-independent: find an alternative
ending `-et`, look for another whose final word equals that word with `et`
replaced by `a`, and if found emit the `-et` alternative with `(-a)` appended
and drop the other. Alternatives not in such a pair pass through untouched,
and a slot with no pair is unchanged.

`projector.js` is the only reader of the inflection slots in the whole
service (verified), so the transform is fully contained.

### D7 — The projector spec is corrected to shipped behaviour where it is already wrong

The three requirements this change rewrites are brought in line with what the
hand-revised projector actually does (E Norwegian-only and plain-`<div>`
wrapped; the italic en/de header on X; variants as centred blocks), each
marked with a `CORRECTED` annotation naming why, per the repo's documentation
convention that a stale claim must not be readable without its correction.

**This is a spec correction, not a behaviour change.** The builder must NOT
"restore" the pre-drift rendering. Operator feedback outranks specs
(`docs/15-agentic-workflow.md`).

## Risks / Trade-offs

- **Corpus-wide content churn.** Changing the projector rewrites every
  already-minted word and expression card, because every publish regenerates
  all minted cards' content and compares. The first publish after this ships
  a content update for essentially the whole lexic corpus. → Correct and
  intended; it must be called out in the batch's `OPERATOR-CHECKLIST.md` so a
  very large `wouldUpdate` set is read as success, not as a bug.

- **A streaming response is easy to get subtly wrong.** Buffering anywhere —
  in the handler, a proxy, or the client's reader — reproduces exactly the
  symptom being fixed. → The acceptance criterion is written as an observed
  intermediate state, not as "progress is reported": the tester must see a
  count that is neither 0 nor the total.

- **The cache could serve a stale value if a blob's bytes were ever mutated
  in place.** → They are not: blob paths are the sha256 of their contents, and
  a lifted copy is written as a *new* file under its own hash. The invariant
  the cache depends on is the one the storage layer already guarantees.

- **The log starts empty, so the operator's immediate question — "did the
  rule already run on my cards?" — is still not answered by the log itself.**
  → Accepted knowingly. D4 answers it instead: measure, and listen to any
  card against its original.

- **Dropping empty senses changes numbering the operator sees in stabbur.**
  A card's sense `2` may be stabbur's sense `3`. → Accepted; the alternative
  (visible gaps) was rejected in design. Worth remembering when diagnosing a
  future "wrong sense number" report.

- **Truncating en/de to one value loses nuance on polysemous words.** →
  Accepted; the operator reads Norwegian definitions on E and wants the
  foreign header as a hint, not a dictionary.

## Migration Plan

1. Two additive schema objects in builder's database: the loudness cache
   table and the lift log table. Both are new; nothing is altered or dropped,
   so there is no destructive step and no rollback data loss.
2. No backfill of either table. The cache fills on the first measure pass;
   the log fills from the next lift onward.
3. Deploy is a normal rebuild + restart of `mjolnir-builder`. Rolling back is
   reverting the code; the two new tables become inert, and no existing
   column's meaning changed.
4. The first publish after deploy carries the corpus-wide content rewrite
   described under Risks. Nothing on the device needs a migration — it is an
   ordinary content update over the existing OTA path.

## Open Questions

- **Known spec/code drift NOT addressed here, deliberately.** The
  transcription requirement in `builder-pipeline` still documents the legacy
  `'` and `"` tone spellings, which commit `e5a90e73b` removed from
  `projector.js` — it now accepts `¹`/`²` only. This change does not touch
  that requirement and the builder must not touch that code. It should be
  raised with the operator as a new backlog item: either the spec is
  corrected, or legacy rows still carrying `'`/`"` are silently rendering
  their tone marks as literal quote characters, which would be a real bug.
