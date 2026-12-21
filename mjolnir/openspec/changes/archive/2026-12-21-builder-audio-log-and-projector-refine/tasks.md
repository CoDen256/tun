## 1. Projection — sense survival and numbering

- [x] 1.1 In `builder/src/projector.js`, derive the surviving sense list once: a sense survives when it has at least one non-empty Norwegian (`nb`/`no`) definition value OR at least one example carrying `nb` text. Drop the rest.
- [x] 1.2 Build both `senseLines` (E) and `examplesBlocks` (X) from that one list, numbering by position in it, so E and X can never disagree about a sense's number.
- [x] 1.3 Keep the `—` placeholder for a surviving sense that has examples but no Norwegian definition — it still needs its number on E.
- [x] 1.4 Update `builder/test/projector.test.js` for dropped-and-renumbered senses, including the "examples but no nb definition survives" case.

## 2. Projection — examples

- [x] 2.1 Truncate each sense's examples to its first `nb`-carrying example; a sense whose examples all lack `nb` still contributes no paragraph.
- [x] 2.2 Add a sentence-form helper: upper-case the first character, append `.` unless the sentence already ends in `.`, `!`, `?`, `…`, or a closing quote following one of those. Apply it to the projected example sentence only — never to stored data.
- [x] 2.3 Truncate the X paragraph header to at most the first `en` value and at most the first `de` value, `en` before `de`, joined by ` / `. Leave the `nb` list on E untruncated.
- [x] 2.4 Update the example/definition expectations in `builder/test/projector.test.js`.

## 3. Projection — verb forms

- [x] 3.1 Remove `participleBlock` and its call site from the word projector's `X`. Leave the `presens`/`preteritum`/`perfektum` lines on `N` untouched.
- [x] 3.2 Implement the `-et`/`-a` collapse in `formLines`, scoped to the `preteritum` and `perfektum` slots only: split on `/`, match an alternative ending `-et` against another whose FINAL WORD is that word with `et` → `a`, emit the `-et` alternative with `(-a)` appended, drop the `-a` one. Order-independent. Non-paired alternatives pass through verbatim.
- [x] 3.3 Confirm by test that the collapse reaches a word's `variants` (they render through `formLines`) and reaches no other inflection slot.
- [x] 3.4 Update `builder/test/projector.test.js`: participle block gone, collapse in both orders, `har samlet/har samla` → `har samlet(-a)` with no duplicated `har`, `presens` of `samlet/samla` left alone.
- [x] 3.5 Run the full builder test suite and fix every expectation the projector change invalidates — do not weaken an assertion to make it pass.

## 4. Loudness measurement cache

- [x] 4.1 Add a `sha256 → measured LUFS` table to builder's schema (additive; no alteration of existing tables).
- [x] 4.2 Route `measureLoudnessLufs` in `builder/src/audioSnapshot.js` through the cache: read before shelling out to `ffmpeg`, write through after a successful measurement.
- [x] 4.3 Do NOT cache an unmeasurable/failed result as a value, so a transient failure is retried on the next pass.
- [x] 4.4 Count cache hits and fresh measurements per pass and return them with the measure result.
- [x] 4.5 Test: measuring the same blob twice invokes `ffmpeg` once; changing the loudness rule does not discard cached measurements.

## 5. Measure pass progress

- [x] 5.1 Give `measureExistingCards` (`builder/src/audioRetrospective.js`) a progress callback invoked per card with `(done, total)` and the card being measured.
- [x] 5.2 Make `GET /builder/api/audio/measure` stream: emit one progress record per card and a final record carrying the full result. The response must begin flowing BEFORE any blob work starts, or the symptom being fixed reappears.
- [x] 5.3 Rewrite the Audio page's `measure()` to read the stream: disable the button, show a determinate bar and a live `Measuring N of M cards…` count, then render the existing results table from the final record.
- [x] 5.4 Show the cache summary from 4.4 under the completed table.
- [x] 5.5 Make sure an error mid-stream still surfaces to the operator rather than leaving the bar stuck.

## 6. "Original" playback

- [x] 6.1 Carry each measured card's raw stabbur source hash (`card_slots.audio_sha256`) on the measure result rows, alongside the published and the would-be-published hashes.
- [x] 6.2 Relabel the first playback control `▶ original` and point it at the source hash; keep `▶ after` on the pass's resulting hash.
- [x] 6.3 Add the one-line note under the table explaining that "original" is always stabbur's untouched recording.

## 7. Audio change log

- [x] 7.1 Add the append-only lift-log table to builder's schema: card, build id, timestamp, loudness before, gain, loudness after, source sha256, published sha256. Additive only; no backfill.
- [x] 7.2 Write one row from `recordPublishedAudio` (`builder/src/mint.js`) when, and only when, the published hash changed AND the outcome was a lift — inside the same publish transaction that moves the hash.
- [x] 7.3 Verify no row is written by the read-only measure/forecast paths, by a first-time audio publish, by a re-trim, or by a failed publish.
- [x] 7.4 Add a read API returning the log grouped by build, newest build first, with each build's card count.
- [x] 7.5 Render the "Audio change log" panel at the bottom of `/builder/audio` per `mockups/builder-audio-progress-log.html`: build header rows, entries beneath, before/gain/after, and `▶ original` / `▶ published` per entry.
- [x] 7.6 Render the empty state as its own explanation — nothing lifted since the log began, use the pass above to hear any card against its original — never a bare empty table.
- [x] 7.7 Test: a lift writes exactly one row; a second lift of the same card adds a second row and leaves the first intact.

## 8. Close out

- [x] 8.1 Run the full `mjolnir/builder` test suite green. (206/208 pass; UNRESOLVED: one pre-existing `deckConsolidationPipeline` failure — pruneRetiredDecks skips decks whose `decks` row the consolidation migration already deleted; red before this change, outside it.)
- [x] 8.2 Verify every criterion in `acceptance.md` against the running dev stack, by observing the UI — not by reading code or trusting logs.
- [x] 8.3 Record in the batch's `OPERATOR-CHECKLIST.md` that the first publish after deploy rewrites essentially the whole lexic corpus's card content, and that a very large `wouldUpdate` set is the expected outcome, not a fault.
- [x] 8.4 (already present in BACKLOG.md Quick Log — not duplicated) Surface the transcription spec/code drift from `design.md`'s Open Questions as a new backlog item. Do NOT fix it in this change.
