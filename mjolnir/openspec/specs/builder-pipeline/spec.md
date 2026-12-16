# builder-pipeline

## Purpose

Defines the publish pipeline that pulls ready notes from stabbur, determines
eligibility and deck assignment, mints and regenerates card content, and
drives both scheduled and on-demand publishing, including the dry-run
forecast view.
## Requirements
### Requirement: Only audio-bearing ready notes are eligible
The system SHALL exclude any note lacking an `audio_blob` from eligibility,
regardless of its `type`, with no exception for any note type.

#### Scenario: A ready note with no audio
- **WHEN** builder pulls notes from stabbur and a returned note has
  `status=ready` but no `audio_blob`
- **THEN** that note is excluded from the current run and reconsidered on the
  next run

### Requirement: Deck assignment by family, not by individual type/PoS
The system SHALL assign every eligible note to one of 2 deck families —
**superseded by deck-consolidation** (operator decision, 2026-11-04): the
original 10-way type/PoS split (`Deck assignment by type, then by PoS,
with a catch-all`) concentrated too little volume into several decks for
`builder-sliding-window-shipping`'s multiple-of-5 flush threshold to be
reached in practice. `type=word` notes (any PoS) and `type=expression`
notes SHALL resolve to the `lexic` family; `type=grammar`,
`type=listening`, and `type=pronunciation` notes SHALL resolve to the
`practice` family. Each family resolves to an actual deck code via
`deck-rollover`'s capacity-aware resolution, not a single fixed code.

#### Scenario: Any word-PoS note resolves to the lexic family
- **WHEN** an eligible `type=word` note is assigned a deck, regardless of
  its `pos`
- **THEN** it resolves to the `lexic` family (no PoS produces a different
  family — the former per-PoS deck split no longer applies)

#### Scenario: Expression resolves to the lexic family, not its own deck
- **WHEN** an eligible `type=expression` note is assigned a deck
- **THEN** it resolves to the `lexic` family, the same family every
  word-PoS note resolves to

#### Scenario: Single-occurrence types resolve to the practice family
- **WHEN** an eligible note has `type` grammar, listening, or pronunciation
- **THEN** it resolves to the `practice` family

### Requirement: Existing cards are migrated to their new family's deck codes exactly once
The system SHALL provide a one-time, operator-triggered migration that
moves every previously-minted card to a new id consistent with its new
family's active deck code (per deck-rollover's resolution), updating every
table that references that card by id, and SHALL NOT run this migration
automatically as part of routine hub startup.

#### Scenario: A card minted under the old per-PoS scheme is migrated
- **WHEN** the migration runs and a card's old deck code's notes now belong
  to the `lexic` family
- **THEN** the card receives a new id under the `lexic` family's currently
  active code, and every row in `card_content`, `pending_occurrences`,
  `staged_occurrences`, `occurrence_shipments`, and `minted_notes` that
  referenced the old id now references the new one

#### Scenario: The migration is all-or-nothing
- **WHEN** the migration encounters any error partway through
- **THEN** the entire migration rolls back — no card ends up partially
  migrated (new id created but old references not yet repointed, or vice
  versa)

#### Scenario: Study progress is not preserved across the merge
- **WHEN** a card moves to its new family's deck as part of this migration
- **THEN** its position in the new deck's `Cards[]` reflects migration
  order only — no attempt is made to preserve which occurrences the
  device had already drawn under the old deck's `PullCounter`

### Requirement: Every deck with at least one newly-eligible note mints that run
The system SHALL NOT withhold minting a newly-eligible note based on how
many other notes are newly-eligible in the same deck — **superseded by
D91** (operator decision, 2026-10-25): the original 6-note floor is removed
entirely. A card's first occurrence (`A`, or a single-occurrence type's own
letter) becomes eligible — and is staged — the run it is minted (see
`occurrence-shipment-windowing`: staging ≠ shipping, builder-sliding-
window-shipping); any remaining occurrence for a multi-occurrence type is
queued in a persisted, cross-batch table and drained (then itself staged,
not appended) once 11 other occurrences have landed in that deck, across
however many subsequent publishes that takes (see
`tun/docs/03-data-model.md`'s "Appending new cards to an existing deck").

#### Scenario: A deck with 1 newly-eligible note
- **WHEN** a run finds exactly 1 unminted, eligible note assigned to a deck
- **THEN** it is minted and its first occurrence is staged this run, with no
  minimum batch size required for minting itself (whether it also flushes
  into `Cards[]` this run depends on `occurrence-shipment-windowing`'s
  multiple-of-5 rule, independent of minting)

#### Scenario: A multi-occurrence card's second occurrence is queued, not dropped
- **WHEN** a word/expression note is minted and its card's occurrence set is
  `{A, E}`
- **THEN** `A` is staged this run (not appended directly), and `E` is queued
  at `remaining = 11` rather than staged immediately

#### Scenario: A queued occurrence drains once enough new occurrences land
- **WHEN** a deck's cumulative count of newly-staged occurrences since a
  pending row was queued reaches 11
- **THEN** the pending row is removed and its occurrence is staged (not
  appended directly to `Cards[]` — occurrence-shipment-windowing)

#### Scenario: A deck with no new cards in a run leaves its queue untouched
- **WHEN** a run mints no new cards for a given deck
- **THEN** that deck's pending occurrence rows are not decremented this run

### Requirement: Every publish regenerates all existing minted cards' content
The system SHALL regenerate the `N`/`E`/`X`/`A` content of every
previously-minted card from stabbur's current note state on every publish
that runs, not only for newly-minted cards, while never altering an existing
card's id, deck assignment, or `Cards[]` position, and SHALL persist each
regenerated card's content into `card_content` so it survives independently
of any bundle file.

#### Scenario: A note is edited after being minted
- **WHEN** a note whose card was minted in an earlier publish is edited on
  stabbur before the next publish
- **THEN** the next publish's bundle reflects the edited content for that
  card's existing id, with its `Cards[]` position and `card_slots` row
  unchanged, and `card_content` for that card is overwritten with the new
  content

#### Scenario: A note is tombstoned after being minted
- **WHEN** a note whose card was minted in an earlier publish is later
  tombstoned on stabbur (excluded from every future pull)
- **THEN** the next publish's bundle still includes that card with its last
  known content, read from `card_content`, not blank or missing

### Requirement: The pipeline is a stateless projection onto the active logic bundle
The system SHALL NOT depend on any single persistent, incrementally-mutated
bundle file to carry forward deck/card state between publishes. Every
publish run SHALL start from the currently-active `logic_bundles` entry and
fully reconstruct the deck/card data from `card_slots`, `card_content`,
`occurrence_shipments`, and `pending_occurrences`, before minting or
appending anything newly eligible.

#### Scenario: The active logic bundle changes between two publishes
- **WHEN** an operator activates a different `logic_bundles` row between one
  publish and the next
- **THEN** the next publish builds its deck/card data onto the newly-active
  bundle, with every previously-minted card's content and occurrence order
  reconstructed from `hub`'s own tables, not read from any file left behind
  by the previous publish

#### Scenario: Occurrence order is reconstructed, not read from a file
- **WHEN** a publish run reconstructs a deck's `Cards[]` array
- **THEN** the order matches `occurrence_shipments` ordered by id for that
  deck, exactly as it was when each occurrence actually shipped

### Requirement: Projection from note type to card shape is pure and stateless
The system SHALL derive a card's `{N, E, X, A}` fields and its occurrence set
solely from the note's `type` (and its content), computing this fresh on
every run rather than reading a stored projection.

#### Scenario: Re-running projection on unchanged input
- **WHEN** the same note is projected twice with no change to its content or
  type
- **THEN** both projections produce identical `{N, E, X, A}` output

### Requirement: Publishing triggers on a schedule and on demand
The system SHALL run the full pipeline automatically on a recurring schedule,
and SHALL additionally run it immediately on an explicit operator request,
with both paths subject to the same eligibility rules (no floor — D91).

A scheduled run SHALL publish only when the run would actually change what the
device receives: when a deck has a newly-eligible note, when regenerating an
already-minted card produces content differing from what is stored, when a
card's audio would resolve to a different hash than the one last published, or
when minted content exists that was never successfully published. A scheduled
run that finds none of these SHALL NOT publish.

"Nothing new" alone is NOT the skip condition. An earlier run's mint may have
succeeded while its publish step failed; that state MUST still be retried, and
is covered by the unpublished-minted-content trigger above.

#### Scenario: Scheduled run with no eligible notes anywhere and nothing ever minted
- **WHEN** the scheduled run executes, no deck has any newly-eligible note,
  and no note has ever been minted
- **THEN** no build_jobs row is created and no publish occurs

#### Scenario: Scheduled run with nothing new and nothing changed
- **WHEN** the scheduled run executes, no deck has any newly-eligible note,
  every already-minted card regenerates to the content already stored, every
  card's audio resolves to the hash already published, and the last publish
  succeeded
- **THEN** no publish occurs and no new bundle is produced

#### Scenario: Scheduled run with nothing new but a note edited since the last publish (D103)
- **WHEN** the scheduled run executes, no deck has any newly-eligible note,
  but regenerating an already-minted card produces content differing from
  what is stored
- **THEN** a build job runs and a publish is attempted, because the device
  would otherwise keep content the authoring system has superseded

#### Scenario: Scheduled run after a mint whose publish failed (D103)
- **WHEN** the scheduled run executes, no deck has any newly-eligible note,
  and a previous run minted content that no publish has yet shipped
- **THEN** a build job runs and a publish is attempted — "nothing new" is not
  treated as "nothing to do," since an earlier run's mint may have succeeded
  while its publish step failed, and no later run may otherwise ever retry
  completing it

#### Scenario: Scheduled run after the loudness rule changed
- **WHEN** the loudness rule has changed such that a published card's audio
  would now resolve to a different hash
- **THEN** a build job runs and a publish is attempted

#### Scenario: Operator requests an immediate publish
- **WHEN** the operator triggers a publish from the UI
- **THEN** the pipeline runs immediately, independent of the schedule and
  independent of whether anything changed

### Requirement: The forecast reflects the same logic as a real run, without minting
The system SHALL expose a dry-run view that executes the same pull,
eligibility, and deck-assignment logic as a real publish, reporting the
actual `(card, side, note)` occurrences that would become eligible and the
occurrences that would be newly queued (eligible in a later run, not this
one) — not a per-deck count — while performing no writes to `card_slots`,
`decks`, `Cards[]`, `pending_occurrences`, `occurrence_shipments`,
`staged_occurrences`, or any card content. Because becoming eligible no
longer means shipping immediately (occurrence-shipment-windowing), each
eligible entry SHALL also report whether this run's flush would actually
ship it or merely stage-and-hold it, and the per-deck report SHALL surface
each deck's staged-before-this-run/would-flush/would-hold counts so an
operator can't mistake "eligible" for "ships today."

#### Scenario: Forecast after a real publish
- **WHEN** the operator views the forecast immediately after a run that
  published everything currently eligible
- **THEN** no occurrences appear in the "would become eligible" list,
  matching the real run's outcome

#### Scenario: Forecast distinguishes becoming eligible from queuing
- **WHEN** the forecast includes a newly-eligible word-type note
- **THEN** its `A` occurrence appears in the eligible list and its `E`
  occurrence appears separately in the "would queue" list

#### Scenario: Forecast distinguishes shipping from staging-and-holding
- **WHEN** a deck's existing staged count plus what this run would newly
  stage reaches a multiple of 5
- **THEN** the eligible entries within that flushed window are reported as
  actually shipping this run; any entries beyond it are reported as staged
  and held, not shipping

#### Scenario: Forecast does not mutate state
- **WHEN** the operator views the forecast any number of times
- **THEN** no `card_slots` row, `publications` row, or bundle file is created
  as a result

#### Scenario: A deck's pending queue depth is shown even with zero newly-eligible notes today
- **WHEN** a deck has one or more rows in `pending_occurrences` but zero
  newly-eligible notes in the current forecast
- **THEN** that deck still appears in the forecast's per-deck report, with its
  real, current pending-occurrence queue depth — not omitted

#### Scenario: The forecast predicts which existing cards' content would change
- **WHEN** an already-minted note's content (or the projection logic itself)
  has changed since that card's content was last stored
- **THEN** the forecast reports that card's id among the cards whose content
  would be updated by the next publish, distinct from newly-minted cards

#### Scenario: The forecast reports no content changes when nothing changed
- **WHEN** no already-minted note's content differs from what's currently
  projected for it
- **THEN** the forecast's would-update list is empty

### Requirement: Audio manifest entries respect a note's trim selection
The system SHALL produce a card's audio manifest entry from the bytes
selected by `audio_sel_ms` when present, rather than the full original blob,
and SHALL leave the original blob in stabbur's canonical store untouched.

The entry SHALL additionally reflect the loudness rule: after trimming and any
format conversion, a clip the rule selects is lifted, and the entry references
the lifted copy. The original blob remains untouched by this as well.

#### Scenario: A note with a trim selection
- **WHEN** a card's source note has `audio_sel_ms` set to a sub-range of its
  `audio_blob`
- **THEN** the audio manifest entry for that card references bytes trimmed
  to that range, and the original untrimmed blob remains available and
  unmodified

#### Scenario: A note with no trim selection
- **WHEN** a card's source note has `audio_sel_ms` null
- **THEN** the audio manifest entry references the original blob unchanged,
  unless the loudness rule lifts it, in which case it references the lifted
  copy

#### Scenario: A trimmed clip that the loudness rule lifts
- **WHEN** a card's clip is trimmed and the trimmed result is quieter than
  the lift floor
- **THEN** the manifest entry references a copy that was trimmed first and
  lifted second, and the untrimmed original is unmodified

### Requirement: A blob whose duration cannot be probed never fails the publish
The system SHALL tolerate failure of every probe it runs over a bundle's audio,
including the duration probe, and SHALL continue the run with that clip shipped
as best it can be rather than aborting (D-F1).

#### Scenario: A blob the duration probe cannot read
- **WHEN** probing a clip's duration fails
- **THEN** the publish continues, that clip is shipped without the clamp the
  duration would have provided, and every other note in the run is unaffected

#### Scenario: One bad blob among many
- **WHEN** exactly one clip in a bundle is unreadable and the rest are fine
- **THEN** the publish completes and mints every other card

### Requirement: Draining the occurrence queue is deterministic
The system SHALL drain pending occurrences in a fixed, reproducible order
(insertion order) when multiple rows reach `remaining <= 0` in the same run.

#### Scenario: Two rows cross zero in the same run
- **WHEN** two pending occurrences in the same deck both reach
  `remaining <= 0` during one run's drain step
- **THEN** the one queued earlier is always appended to `Cards[]` before the
  one queued later, on every run given the same inputs

### Requirement: The forecast reports each deck's absolute lifetime totals alongside this-run deltas
The system SHALL report, for every deck in the forecast's per-deck list,
absolute lifetime totals — cards minted, occurrences eventual, occurrences
shipped, occurrences currently staged, occurrences currently pending — in
addition to (not instead of) the existing this-run-scoped fields
(`newlyEligibleCount`, `wouldFlushCount`, `wouldHoldCount`,
`pendingQueueDepth`). "Occurrences eventual" SHALL be derived from each
deck's content-type occurrence shape (one occurrence per card for
single-occurrence types; two per card for two-occurrence types), not stored
separately.

#### Scenario: A deck with prior history and no activity this run
- **WHEN** the operator views the forecast for a deck that minted no new
  cards this run but has previously shipped and staged occurrences
- **THEN** that deck's absolute totals (cards minted, shipped, staged,
  pending) are still reported, not omitted because this run's deltas are
  all zero

#### Scenario: A brand-new deck with its first run
- **WHEN** a deck mints its very first card during the current run
- **THEN** its absolute totals reflect that first card (1 minted, 1 or 2
  occurrences eventual depending on type) rather than reading as empty

### Requirement: Pending occurrences are reported grouped by drain tier, not only as a flat count
The system SHALL report, for every deck with pending occurrences, the
breakdown of those occurrences by their current `remaining` value (how many
more new cards must land, deck-wide, before that group drains), including
each group's card list — not only the flat depth and single
oldest-`remaining` value the forecast currently exposes.

#### Scenario: Multiple pending occurrences share the same remaining count
- **WHEN** a deck has several pending occurrences that all currently have
  `remaining = 7`
- **THEN** they are reported as one group of 7-away occurrences (with their
  card ids), not as individual unrelated entries

#### Scenario: Pending occurrences span several distinct remaining counts
- **WHEN** a deck's pending occurrences have `remaining` values of 1, 2, and
  11
- **THEN** three separate groups are reported, ordered by ascending
  `remaining`, each listing only the occurrences at that exact value

### Requirement: A failed publish consumes no occurrences
`runPublish` SHALL NOT delete a `staged_occurrences` or
`pending_occurrences` row unless the occurrence that row represents is
durably recorded in `occurrence_shipments` by the same run. A run that
fails at any point SHALL leave both tables exactly as it found them.

This extends D-H1's existing one-directional guarantee ("a run that fails
anywhere above this line leaves zero shipment rows") to cover the opposite
direction. Today `flushShippable` deletes the staged rows it returns and
`drainPendingOccurrences` deletes the queue rows that reached
`remaining <= 0`, both from inside `flushDeck` — which runs before
`publish()`, `writePublication` and `recordShipments`, with no transaction
spanning them. Since `replay()` reconstructs every deck's `Cards[]` purely
from `occurrence_shipments`, an occurrence deleted but never recorded is
unrecoverable: the only other copy lived in the in-memory model that
`runPublish`'s `finally` discards.

The D86 self-heal path masks most of this (a card absent from the bundle
gets its occurrences re-staged from scratch) but SHALL NOT be relied on as
the recovery mechanism: it only triggers for cards missing from the rebuilt
model, so any card that already has a shipped occurrence is recreated by
`replay`, seen as present, and never re-staged. Occurrences lost for such a
card are lost permanently.

#### Scenario: a run that dies after the flush loses nothing
- **GIVEN** a deck whose staged occurrences have just been flushed into the
  in-memory model by `flushDeck`
- **AND** the card owning one of those occurrences already has an earlier
  occurrence in `occurrence_shipments`
- **WHEN** the run fails before `recordShipments` (for any reason — a
  throwing `ensureBlobsPresent`, a failed `publish()`, or the process being
  killed outright)
- **THEN** that occurrence SHALL still be present in `staged_occurrences`
  (or `pending_occurrences`, per where it was before the run)
- **AND** a subsequent successful publish SHALL ship it
- **AND** no manual database repair SHALL be required

#### Scenario: a queued occurrence whose countdown drained is not lost
- **GIVEN** a `pending_occurrences` row that reaches `remaining <= 0` during
  a run and is therefore staged by `drainPendingOccurrences`
- **WHEN** the run fails before `recordShipments`
- **THEN** that row SHALL still be queued at its pre-run `remaining` value,
  so the next run drains it again rather than dropping the occurrence

#### Scenario: a crash between record and publish loses nothing and reuses no id
- **GIVEN** a run whose consumption transaction has committed (publication
  row, shipment rows, deletes) but whose `publish()` never ran
- **WHEN** the next publish runs
- **THEN** it SHALL use a fresh buildId (never the committed one with
  different bytes), and its bundle SHALL contain every occurrence the
  committed shipment rows recorded, because `replay` rebuilds from
  `occurrence_shipments`

### Requirement: An occurrence ships exactly once, A before E
The pipeline SHALL enforce uniqueness of `(card_id, letter)` across each of
`staged_occurrences`, `pending_occurrences` and `occurrence_shipments` with
database constraints, and the D86 recovery path SHALL drain the pending
queue at most once per deck per run, after that deck's recovered `A`
occurrences are staged.

#### Scenario: mass recovery into a deck with a non-empty queue
- **GIVEN** a deck recovering many cards via D86 while `pending_occurrences`
  holds queued `E` rows
- **WHEN** the run completes
- **THEN** no `(card_id, letter)` SHALL appear twice in
  `occurrence_shipments` or `staged_occurrences`
- **AND** no already-drained `E` SHALL be re-queued
- **AND** for every recovered card with both letters, its `A` SHALL precede
  its `E` in shipment order

### Requirement: Occurrence-ledger integrity is operator-visible
The console SHALL surface an integrity check: every owed occurrence of every
minted card exists in exactly one of shipped/staged/pending, with no
duplicate `(card, letter)` and no shipped `E` whose own `A` is unshipped. A
banner listing offending card ids SHALL render when and only when anomalies
exist.

#### Scenario: a duplicate row becomes visible
- **GIVEN** a duplicate staged row inserted directly via SQL
- **WHEN** the operator opens the builder page
- **THEN** an integrity banner SHALL name that card id
- **AND** removing the row SHALL make the banner disappear on reload

### Requirement: Publish-time version facts are restamped into the bundle at publish
The system SHALL restamp, into the bundle it is about to publish, every
version fact that is determined at publish time — the build identity, the
data revision, and the build timestamp — before the bundle's hash is computed
and the bundle is published. Facts determined at assemble time, namely the
base version and the patch revision, SHALL NOT be restamped.

The restamp SHALL locate each value by its constant name in the bundle, not
by the literal that assemble happened to bake, so that it succeeds regardless
of what the bundle currently says.

#### Scenario: A second publish from the same logic bundle
- **WHEN** a logic bundle that has already been published once is published
  again with a new data revision
- **THEN** the newly published bundle carries the new build identity, the new
  data revision and the new build timestamp, none of them still showing the
  values baked at assemble time

#### Scenario: The bundle's hash reflects the restamped values
- **WHEN** a publish restamps the bundle's publish-time facts
- **THEN** the published bundle's recorded hash is the hash of the bundle
  containing the restamped values

### Requirement: The build timestamp and the publication record are the same instant
The system SHALL use one timestamp for both the build timestamp stamped into
the bundle and the publication record written for that publish, so the
device's reported build time and the console's publication history cannot
disagree.

#### Scenario: Comparing the device's build time to the publication record
- **WHEN** a publish completes
- **THEN** the build timestamp carried by the published bundle equals the
  publication record's creation instant

### Requirement: A deck's on-device description carries the counts actually in the bundle
The system SHALL format, into each deck's description in the published
bundle, the operator's own description text followed by the number of cards
and the number of occurrences that deck actually contains in the bundle being
published. These counts SHALL NOT be written into the database — the
operator's text remains the only stored part of the description.

#### Scenario: Publishing a deck that flushes occurrences in this run
- **WHEN** a deck flushes occurrences during a publish
- **THEN** the published deck description's counts include those
  just-flushed occurrences, rather than the counts as they stood before the
  flush

#### Scenario: The operator edits a deck's description
- **WHEN** the operator edits a deck's description text
- **THEN** only their text is stored, and the counts are re-derived at the
  next publish rather than being persisted alongside it

#### Scenario: Counts describe the bundle, not eventual totals
- **WHEN** a deck holds cards whose further occurrences are still staged or
  queued
- **THEN** the description's occurrence count is the number present in the
  bundle, not the number those cards will eventually contribute

### Requirement: Translations are one line per language, joined within a language
For listening, pronunciation and grammar notes, the projection SHALL build the
E face by grouping a note's translations by language:
- one line per language, in the order each language is first seen in the
  note's translations
- within a line, that language's values in stored order, joined by ` / `
- the lines joined by `<br>`, inside one `<div class="center">` wrapper

A translation without a language SHALL be grouped under a single no-language
line rather than dropped. No translation value SHALL be omitted. Word and
expression notes do NOT use this rule; their E face is built from senses.

#### Scenario: Two values in one language
- **WHEN** a listening note with translations en "hurry", en "rush" is projected
- **THEN** E is exactly `<div class="center">hurry / rush</div>`

#### Scenario: Two languages, one value each
- **WHEN** a grammar note with translations en "hurry", de "eilen" is projected
- **THEN** E is exactly `<div class="center">hurry<br>eilen</div>`

#### Scenario: Several values across several languages
- **WHEN** a listening note with translations en "hurry", de "eilen", en "rush", de "hasten" is projected
- **THEN** E is exactly `<div class="center">hurry / rush<br>eilen / hasten</div>`

#### Scenario: Unchanged for one value per language
- **GIVEN** any listening, pronunciation or grammar note that carries at most one translation per language
- **WHEN** it is projected
- **THEN** E is byte-identical to what the previous projection produced for it

#### Scenario: Language order follows first appearance
- **WHEN** a listening note with translations de "eilen", en "hurry", de "hasten" is projected
- **THEN** E is exactly `<div class="center">eilen / hasten<br>hurry</div>`

#### Scenario: A translation with no language is kept
- **WHEN** a listening note with translations en "hurry" and one value "skynde" with no language is projected
- **THEN** E contains both values, on separate lines, and neither is dropped

### Requirement: Transcription tones render as superscript digits
The projection SHALL render a note's transcription as `[&ensp;<ipa> ]`, where
`<ipa>` is the stored transcription with these changes:
- any leading or trailing `/`, `[`, `]` and whitespace removed
- every `¹` or `'` replaced by `<div class="sup">1</div>`
- every `²` or `"` replaced by `<div class="sup">2</div>`

A note with no transcription SHALL produce no transcription markup at all.
This applies to word, listening and pronunciation notes alike, inside the
wrappers they already use.

#### Scenario: New-style tone
- **WHEN** a word note with transcription `²lyːvə` is projected
- **THEN** N contains `<div class="supWrap">[&ensp;<div class="sup">2</div>lyːvə ]</div>`

#### Scenario: Legacy tone and slashes
- **WHEN** a pronunciation note with transcription `/'kɑːlv/` is projected
- **THEN** E contains `[&ensp;<div class="sup">1</div>kɑːlv ]`

#### Scenario: Multi-word listening transcription
- **WHEN** a listening note with transcription `deː ²ræɪnər iː ¹dɑːɡ` is projected
- **THEN** N contains `[&ensp;deː <div class="sup">2</div>ræɪnər iː <div class="sup">1</div>dɑːɡ ]` inside its `lg arialFont supWrap` wrapper

### Requirement: The word N face is the headword and its forms
For a word note the projection SHALL build N as one `<div class="center">`
holding these lines, joined by `<br>`:
1. the transcription line, as `<div class="supWrap">…</div>`, when there is
   a transcription
2. the note's `headword` verbatim, or its `text` when `headword` is empty
3. the form lines for its part of speech, each from the slots present:
   - `substantiv`: `sg_def`, `pl_indef` and `pl_def`, each on its own line
   - `adjektiv`: `nøytrum flertall` on one line, then `komparativ superlativ`
   - `verb`: `presens`, `preteritum` and `perfektum`, each on its own line
   - `adverb`: `komparativ superlativ`
   - any other part of speech: none

The projection SHALL NOT repeat the infinitive or prefix `å`/`har`. It SHALL
NOT rebuild the headword from the article, and SHALL NOT show participles or
complements on N. Absent or empty (`{}`) inflections SHALL produce the
headword line alone, never an error.

#### Scenario: Verb
- **WHEN** a word note with headword `å lyve`, transcription `²lyːvə`, pos `verb`, inflections presens `lyver`, preteritum `løy`, perfektum `har løyet`, presens_partisipp `lyvende` is projected
- **THEN** N is `<div class="center"><div class="supWrap">[&ensp;<div class="sup">2</div>lyːvə ]</div><br>å lyve<br>lyver<br>løy<br>har løyet</div>`

#### Scenario: Verb with empty inflections does not crash
- **WHEN** a word note with headword `å ta farvel`, pos `verb`, inflections `{}` and no transcription is projected
- **THEN** projection succeeds and N is `<div class="center">å ta farvel</div>`

#### Scenario: Adverb gains its comparison forms
- **WHEN** a word note with headword `fort`, pos `adverb`, inflections form `fort`, komparativ `fortere`, superlativ `fortest` is projected
- **THEN** N ends with `fort<br>fortere fortest</div>`

#### Scenario: Noun headword is not rebuilt
- **WHEN** a word note with headword `en tank`, text `tank`, pos `substantiv`, inflections article `en`, sg_def `tanken`, pl_indef `tanker`, pl_def `tankene` is projected
- **THEN** N's lines after the transcription are `en tank`, `tanken`, `tanker`, `tankene`

### Requirement: The E face of word and expression notes is numbered senses
For word and expression notes the projection SHALL build E as one
`<div class="center">` with one line per sense in stored order, joined by
`<br>`. Each line SHALL be built as follows:
- It starts with `<n>. `, where `n` is the sense's 1-based position. It is
  numbered even when the note has only one sense.
- If the sense has a complement, the line continues with
  `<span class="italic darkBlue">(<complement>)</span> `, with the stored
  complement's own outer parentheses removed.
- Then every non-empty definition value of every language, joined by ` / `:
  languages in the order `nb`, `en`, `de`, then any other language
  alphabetically; values in stored order; with no language marker.
  *(CORRECTED 2026-12-15, build session. This read "languages in the sense's
  stored order", which is unexpressible: stabbur stores `definition` as
  Postgres JSONB, which does not preserve insertion order and returns
  two-letter keys alphabetically, so `de` always led. The accepted mockup was
  rendered from a JS object literal and showed `big / large / great / groß`;
  the stored-order rule would have shipped `groß / big / large / great` on
  every mixed-language card. The explicit order reproduces what the operator
  signed off and is deterministic, which stored order never was.)*
- A sense with no definition value shows `—`.

An expression note SHALL add, after the sense lines, one unnumbered line with
its translations' texts joined by ` / `, when it has any. A note with no sense
lines and no such line SHALL have an empty E and SHALL still be minted.

#### Scenario: Several senses, mixed languages, a complement
- **WHEN** a word note's senses are [{definition: {en: ["lie", "tell lies"], de: ["lügen"]}}, {definition: {en: ["lie to someone"]}, complement: "(for noen)"}, {definition: {de: ["schwindeln"]}}]
- **THEN** E is `<div class="center">1. lie / tell lies / lügen<br>2. <span class="italic darkBlue">(for noen)</span> lie to someone<br>3. schwindeln</div>`

#### Scenario: One sense is still numbered
- **WHEN** a word note has exactly one sense with definition {en: ["big", "large"], de: ["groß"]}
- **THEN** E is `<div class="center">1. big / large / groß</div>`

#### Scenario: Language order does not follow the JSONB key order
- **WHEN** a word note has one sense with definition {de: ["groß"], en: ["big", "large", "great"]}, as Postgres returns it
- **THEN** E is `<div class="center">1. big / large / great / groß</div>`

#### Scenario: Expression with translations
- **WHEN** an expression note has senses [{definition: {en: ["not take something too literally"]}}] and translations [{lang: "en", text: "take something with a pinch of salt"}]
- **THEN** E is `<div class="center">1. not take something too literally<br>take something with a pinch of salt</div>`

#### Scenario: No senses is minted with an empty E
- **WHEN** a ready, audio-carrying word note has `senses: []`
- **THEN** it is eligible exactly as before and its E is the empty string

### Requirement: The X face of word and expression notes is numbered example paragraphs and form tables
For word and expression notes the projection SHALL build X as one
`<div class="left">` holding, in order:
1. One `<p>` per sense that has examples. Each starts with that sense's
   number (`<n>. `, the same number as on E), followed by the examples' `nb`
   texts joined by `<br>`. Example translations SHALL NOT appear. A sense
   without examples gets no paragraph, and the numbers of the other senses
   SHALL NOT shift.
2. Verb word notes with at least one participle slot: one `<p>` of
   `<div class="flex">` rows. There is one row per present slot, in the order
   `presens_partisipp`, `perfektum_partisipp`, `perfektum_partisipp_nøytrum`,
   `perfektum_partisipp_flertall`. Each row is
   `<div class="width darkBlue"><label></div><div class="width"><form></div>`,
   with the labels `pres. part.`, `perf. part.`, `perf. part. n.` and
   `perf. part. pl.`
3. Word notes with non-empty `variants`: one `<p>` of `<div class="flex">`
   rows, one per variant. Each row's cells are each a `<div class="width">`
   and hold the variant's headword followed by that variant's N form lines.

`unsorted_examples` SHALL NOT be projected. When none of the three parts has
content, X SHALL be the empty string. The card HTML SHALL use no `<table>`
element.

#### Scenario: Examples keep their sense numbers
- **WHEN** a word note has three senses with examples on senses 1 and 3 only
- **THEN** X holds two paragraphs, starting `1. ` and `3. `

#### Scenario: Participles and variants
- **WHEN** the `å lyve` verb note above also has perfektum_partisipp `løyet` and variants [{headword: "å lyge", inflections: {presens: "lyger", preteritum: "løy", perfektum: "har løyet"}}]
- **THEN** X ends with a paragraph of two participle rows (`pres. part.` / `lyvende`, `perf. part.` / `løyet`) followed by a paragraph with one row whose cells are `å lyge`, `lyger`, `løy`, `har løyet`

#### Scenario: Unsorted examples are ignored
- **WHEN** a word note has no sense examples and one unsorted example
- **THEN** X is the empty string

### Requirement: The run log reports sense coverage
Each publish run's log SHALL report how many of the pulled eligible notes carry
at least one sense, as `senses: <k> of <n> eligible notes carry senses`. It
SHALL NOT warn about a missing `examples` field.

#### Scenario: Run log line
- **WHEN** a publish run pulls 10 eligible notes, 7 of which have a non-empty `senses`
- **THEN** its log contains `senses: 7 of 10 eligible notes carry senses` and no `examples:` line

