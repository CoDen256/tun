# notes-schema

## Purpose

TBD — defines the data model for notes: permanent ids with tombstoning,
language-agnostic fields, flexible translations, the draft/ready status
model, and the structures for inflections and shared grammar rules.

## Requirements

### Requirement: Notes carry a permanent id, even when removed
The system SHALL assign each note a permanent id at creation that is never
reused, and SHALL preserve that id as a tombstone if the note is ever removed
after having been queryable via the read API, rather than deleting the row
outright.

#### Scenario: Removing a draft note
- **WHEN** a note with `status=draft` that has never been returned by the
  read API is deleted
- **THEN** its row is removed entirely

#### Scenario: Removing a note that may have already been pulled
- **WHEN** a note that has `status=ready` (and is therefore eligible to have
  been returned by the read API) is deleted
- **THEN** its id remains resolvable as a tombstone rather than being freed
  for reuse

### Requirement: Notes are language-agnostic
The system SHALL store `source_lang` as a plain field on every note and
SHALL NOT hardcode any assumption that `source_lang` is always Norwegian,
even though every note today has `source_lang="no"`.

#### Scenario: Querying notes by source language
- **WHEN** the read API is queried with `source_lang=no`
- **THEN** only notes whose `source_lang` field equals `"no"` are returned,
  using the same filtering logic that would apply to any other value

### Requirement: Translations support any number of languages
The system SHALL store `translations` as an array of `{lang, text}` pairs,
with no fixed set of allowed languages and no requirement that any specific
language be present. `translations` is the machine translation of the whole
text. It is used by expression, listening, pronunciation and grammar notes,
and not by word notes, whose meaning is carried by senses.

Each pair holds exactly one translation. Several translations in one
language are several pairs. The system SHALL NOT write one pair that joins
several translations with a separator.

#### Scenario: A note with three translations
- **WHEN** an expression note is created with translations in `en`, `de`, and `fr`
- **THEN** all three are stored and returned, with no language silently dropped

#### Scenario: Two English translations
- **WHEN** a note has the English translations "car" and "automobile"
- **THEN** they are stored as two pairs, not as one pair "car / automobile"

### Requirement: Status is draft or ready only, with no published state
The system SHALL restrict `status` to exactly `draft` and `ready`, and SHALL
NOT store any representation of whether a downstream consumer has acted on
the note.

#### Scenario: Attempting to set an unsupported status value
- **WHEN** a request attempts to set `status` to any value other than
  `draft` or `ready`
- **THEN** the request is rejected

### Requirement: Audio is not required for `status=ready`
The system SHALL allow a note to reach `status=ready` with `audio_blob` null,
since "ready" means reviewed and correct, not "has everything a downstream
consumer needs."

#### Scenario: Marking a note ready with no audio yet
- **WHEN** a note with `audio_blob=null` is set to `status=ready`
- **THEN** the update succeeds

### Requirement: Inflections are a flat, Norwegian-shaped structure
The system SHALL store `inflections` as a single flat JSONB object shaped
for Norwegian (per `03-data-model.md`'s per-PoS shapes), without a
per-language wrapper, until a second `source_lang` value actually exists in
the system.

#### Scenario: Storing inflections for a substantiv note
- **WHEN** a `type=word`, `pos=substantiv` note is created with
  `{article, sg_indef, sg_def, pl_indef, pl_def}`
- **THEN** that object is stored exactly as given, with no added
  language-keying wrapper

### Requirement: Grammar notes reference a shared grammar_rule
The system SHALL require `type=grammar` notes to reference a `grammar_rule`
row via `grammar_rule_id`, allowing multiple notes to share the same
explanation.

#### Scenario: Two notes sharing a grammar rule
- **WHEN** two separate `type=grammar` notes are created with the same
  `grammar_rule_id`
- **THEN** both resolve to the same `grammar_rule` content, with no
  duplication of the explanation text

### Requirement: Every note asserts its origin positively
The system SHALL store an `origin` on every note, restricted to exactly
`manual`, `capture`, and `import`, and SHALL NOT permit a note to exist
without one. The system SHALL NOT express any origin as the absence of other
data.

#### Scenario: A hand-authored note
- **WHEN** a note is created by the operator in the authoring UI with no
  capture and no import reference
- **THEN** its `origin` is `manual`, stored as that value explicitly rather
  than inferred from null provenance columns

#### Scenario: Attempting an unsupported origin value
- **WHEN** a request attempts to set `origin` to any value other than
  `manual`, `capture`, or `import`
- **THEN** the request is rejected

#### Scenario: The three origins partition every note
- **WHEN** the complete set of notes is grouped by `origin`
- **THEN** every note falls into exactly one of `manual`, `capture`, or
  `import`, with no note uncategorised

### Requirement: An origin claim is backed by its provenance evidence
The system SHALL require `capture_id` to be present when `origin=capture`,
SHALL require `import_ref` to be present when `origin=import`, and SHALL
require both to be absent when `origin=manual`, enforced at the storage
layer rather than by convention. The system SHALL additionally enforce that
a present `capture_id` references an existing capture, so a captured origin
is referentially backed and not merely non-null.

#### Scenario: Claiming an imported origin without a reference
- **WHEN** a note is written with `origin=import` and no `import_ref`
- **THEN** the write is rejected

#### Scenario: Claiming a captured origin without a capture
- **WHEN** a note is written with `origin=capture` and no `capture_id`
- **THEN** the write is rejected

#### Scenario: Claiming a manual origin while carrying provenance
- **WHEN** a note is written with `origin=manual` and either a `capture_id`
  or an `import_ref`
- **THEN** the write is rejected

#### Scenario: Referencing a capture that does not exist
- **WHEN** a note is written with `origin=capture` and a `capture_id` that
  matches no stored capture
- **THEN** the write is rejected by the storage layer

#### Scenario: Removing a capture a note still references
- **WHEN** a capture is deleted while a note still references it
- **THEN** the deletion is rejected, so a live note's provenance cannot be
  destroyed from underneath it

### Requirement: Imported notes record which external source they came from
The system SHALL store `import_ref` as a structured value identifying the
external source a note was imported from, including which source, which
note within that source, and which import run produced it.

#### Scenario: An imported note's provenance is auditable
- **WHEN** a note with `origin=import` is read via the authoring API
- **THEN** its `import_ref` identifies the source, the source's own note
  identifier, and the import run

#### Scenario: The reference does not create a dependency
- **WHEN** whatever external store the `import_ref` points at is
  unavailable, moved, or deleted
- **THEN** the note remains fully readable and valid, and `import_ref`
  remains a meaningful record on its own

### Requirement: A note's origin is immutable once created
The system SHALL reject any attempt to change a note's `origin` or
`import_ref` after creation, while continuing to allow every content field
to be edited freely.

#### Scenario: Attempting to rewrite provenance
- **WHEN** a request attempts to change an existing note's `origin` from
  `import` to `manual`
- **THEN** the request is rejected and the stored `origin` is unchanged

#### Scenario: Heavily editing an imported note
- **WHEN** the operator rewrites the text, translations, and inflections of
  a note with `origin=import`
- **THEN** every edit is applied and the note's `origin` remains `import`

#### Scenario: Round-tripping an unchanged origin
- **WHEN** a request includes the note's existing `origin` value unchanged
  alongside content edits
- **THEN** the request is accepted
</content>
</invoke>

### Requirement: Existing data is migrated to separate values exactly once
Stored data SHALL be converted to the separate-value shape by migration, in
place, once — never by the reader, and never by guessing at display time.

- `context_text` SHALL be split on its newlines into `examples`, trimmed,
  with empty lines dropped and order kept, and then dropped as a column.
- A translation row's text SHALL be split into separate rows of the same
  language on **every `/` it contains**, with or without spaces around it.
  Each part SHALL be trimmed; a part empty after trimming SHALL be dropped;
  a row that yields no part SHALL be left as it was. Split rows SHALL be
  consecutive and SHALL keep the original row's position and language.
  A segment SHALL be dropped only when it duplicates a row that was already
  separate, or a segment an earlier split in the same note emitted — the
  rule the first migration used. Pre-existing duplicate rows SHALL be left
  alone: this undoes joins, it does not de-duplicate.
- No note SHALL be deleted, and no note SHALL lose a value it held.
- The migration's `downgrade` SHALL refuse: neither split is recoverable.

The capture's own `context_text` is provenance under the ingestion contract
and SHALL NOT be touched.

#### Scenario: Context lines become examples
- **GIVEN** a note whose `context_text` is three lines with a blank line between two of them
- **WHEN** the migration runs
- **THEN** `examples` holds the three non-empty lines in order, and the column is gone

#### Scenario: A spaced slash is split
- **GIVEN** a note with one English translation reading `"hurry / rush"`
- **WHEN** the migration runs
- **THEN** the note has two English translations, `"hurry"` then `"rush"`

#### Scenario: An unspaced slash is split
- **GIVEN** a note with one English translation reading `"hurry/rush"`
- **WHEN** the migration runs
- **THEN** the note has two English translations, `"hurry"` then `"rush"`

#### Scenario: Several slashes in one row
- **GIVEN** a note with one German translation reading `"eilen/hasten / rennen"`
- **WHEN** the migration runs
- **THEN** the note has three German translations, `"eilen"`, `"hasten"`, `"rennen"`

#### Scenario: Position and language are kept
- **GIVEN** a note whose translations are en `"go"`, de `"gehen/laufen"`, en `"walk"`
- **WHEN** the migration runs
- **THEN** the translations are en `"go"`, de `"gehen"`, de `"laufen"`, en `"walk"`, in that order

#### Scenario: A duplicate produced by splitting collapses
- **GIVEN** a note whose translations are en `"hurry/rush"` and en `"rush"`
- **WHEN** the migration runs
- **THEN** the note has exactly two English translations, `"hurry"` and `"rush"`

#### Scenario: A pre-existing duplicate is not touched
- **GIVEN** a note whose translations are en `"x"` and en `"x"`, neither containing a slash
- **WHEN** the migration runs
- **THEN** the note still has both rows

#### Scenario: A value that is only slashes is kept
- **GIVEN** a note with one translation whose text is `" / "`
- **WHEN** the migration runs
- **THEN** that row is unchanged — nothing is deleted

#### Scenario: Nothing is lost
- **WHEN** the migration runs over the whole table
- **THEN** the note count is unchanged and every note that had a translation still has at least one

#### Scenario: Downgrade refuses
- **WHEN** a downgrade is attempted
- **THEN** it fails with a message saying the split cannot be undone

### Requirement: Word and expression notes hold their meaning as senses
The system SHALL store a word or expression note's meanings as `senses`, an
ordered array of sense items, each:
- `definition`: an object keyed by language (`nb`, `en`, `de`), each value
  a non-empty ordered **list of strings** (pills, `senses-editor-rehaul`
  SR1); a sense with examples only has `definition: {}`, so no language
  need be present. Every language key present is kept and shown — a code is
  lowercased and trimmed on migration.
- `complement`: an optional string (e.g. `for`)
- `examples`: an ordered array of `{nb, en?, de?}`
- `provider`: an optional string naming where the sense was taken from

There SHALL be no note-level complement column.

#### Scenario: A sense with its own examples
- **WHEN** a word note `stille opp` is saved with one sense `{definition:{nb:["møte fram"], en:["to turn up"]}, complement:"for", examples:[{nb:"hun stilte opp for laget"}]}`
- **THEN** reading the note returns exactly that sense, with that example inside it

#### Scenario: Two senses, different complements
- **WHEN** a note has two senses, only the first carrying `complement:"for"`
- **THEN** the second sense is returned with no `complement`

### Requirement: Pills compare ignoring case and a leading article
Two definition pills SHALL be equal when they match after trimming,
case-folding and dropping one leading `a`, `an`, `the`, `to`, `der`, `die`,
`das`, `ein` or `eine`. Wherever pills are combined (merge, Prefill, drag), a
pill equal to one already in that language SHALL NOT be added.

#### Scenario: a duck is duck
- **WHEN** a suggestion with `en:["a duck"]` is merged into a sense whose `en` is `["duck"]`
- **THEN** the sense's `en` is still `["duck"]`

### Requirement: Stored definitions are split into pills exactly once
One migration SHALL convert every note's stored senses in place, whatever the
note's type: each `definition[lang]` string becomes the list of its parts
split on ` / ` (space, slash, space), each trimmed, with empty parts and
equal pills dropped. `,`, `;` and a bare `/` SHALL NOT be split. The
migration's `downgrade` SHALL join the lists with ` / `.

#### Scenario: A migrated D172 sense
- **WHEN** a sense has `definition:{en:"car / automobile", de:"jdn./etw. mitnehmen"}` before the migration
- **THEN** after it the sense has `definition:{en:["car","automobile"], de:["jdn./etw. mitnehmen"]}`

### Requirement: Examples no sense owns sit in an unsorted tray
The system SHALL store, on word and expression notes, `unsorted_examples`:
an ordered array of `{nb, en?, de?}`, empty by default. A note MAY be
`ready` while the tray is non-empty.

#### Scenario: Promoting a capture
- **WHEN** a capture with context text "Hun stilte opp i går." is promoted to a word note
- **THEN** the note's `unsorted_examples` is `[{nb:"Hun stilte opp i går."}]` and it has no senses

### Requirement: The citation form is called headword
The system SHALL store a note's citation form as `headword`, written as smia
writes it (a verb with `å`). There SHALL be no `lemma` column.

#### Scenario: A verb's headword
- **WHEN** a word note's headword is set to `å ta opp`
- **THEN** the note is returned with `headword: "å ta opp"` and no `lemma` field

### Requirement: Each note type carries its own set of fields
The system SHALL define which fields a type uses:

| field | word | expression | listening | pronunciation | grammar |
|---|---|---|---|---|---|
| headword, pos, inflections | ✓ | – | – | – | – |
| transcription | ✓ | ✓ | ✓ | ✓ | – |
| audio | ✓ | ✓ | ✓ | ✓ | ✓ |
| senses, unsorted_examples | ✓ | ✓ | – | – | – |
| translations | – | ✓ | ✓ | ✓ | ✓ |
| grammar_rule_id | – | – | – | – | ✓ |

Changing a note's type SHALL NOT delete any stored value. A value of a field
the new type does not use SHALL be kept, and SHALL be shown again when the
type changes back to one that uses it.

#### Scenario: Type change round-trip
- **WHEN** a word note with two senses is changed to `listening`, saved, then changed back to `word`
- **THEN** both senses are present and unchanged

### Requirement: The senses model is migrated in exactly once
Stored data SHALL be converted by one migration, in place:
- For each word and expression note that has translations or examples:
  - it gets exactly one sense;
  - for each language present, `definition[lang]` is that language's
    translation rows joined with ` / ` in stored order;
  - the note's `examples` become the sense's `examples` as `{nb: sentence}`,
    in order;
  - its `translations` are then emptied.
- A word or expression note with neither gets no sense.
- For listening, pronunciation and grammar notes, `examples` SHALL be
  deleted (operator-approved removal) and `translations` SHALL be left
  unchanged.
- `lemma` SHALL be renamed to `headword` with values unchanged.
- The `examples` column SHALL be dropped.
- No note SHALL be deleted. The migration's `downgrade` SHALL refuse.

#### Scenario: A word note with two English and one German translation
- **WHEN** a word note has translations `en:car`, `en:automobile`, `de:Auto` and examples `["Bilen er rød."]` before the migration
- **THEN** after it the note has one sense `{definition:{en:"car / automobile", de:"Auto"}, examples:[{nb:"Bilen er rød."}]}` and empty `translations`

#### Scenario: A listening note
- **WHEN** a listening note has translations `en:hello` and examples `["Hei!"]` before the migration
- **THEN** after it the note has translations `en:hello` and no examples

### Requirement: Stored definitions and transcriptions can be normalized by an operator-run command
stabbur SHALL provide a command with a dry-run mode and an apply mode that,
for every note:
- removes every `{…}` group, and every bracket made only of German case
  markers, from each value of each `senses[].definition` language list;
  merges values that become equal by the pill comparison; and drops values
  that become empty;
- replaces `transcription` with smia's `/ipa/normalize` answer.

The dry run SHALL write nothing and SHALL list each affected note with each
changed field as before → after, and totals. Apply SHALL update each changed
note's modification timestamp. Running apply twice SHALL change nothing the
second time. Values hidden by the note's current type SHALL be normalized
too.

#### Scenario: Gender marks removed
- **GIVEN** a word note whose sense has `definition.de: ["Kerl {m}", "Typ {m}"]`
- **WHEN** the command runs with apply
- **THEN** the sense reads `["Kerl", "Typ"]` and the note's `updated_at` has advanced

#### Scenario: Pills that become equal merge
- **GIVEN** a sense with `definition.de: ["Typ {m}", "Typ"]`
- **WHEN** the command runs with apply
- **THEN** the sense reads `["Typ"]`

#### Scenario: Dry run changes nothing
- **WHEN** the command runs with dry-run
- **THEN** it prints the affected notes and totals, and no note's content or `updated_at` changes

#### Scenario: Idempotent
- **WHEN** apply has run once and runs again
- **THEN** it reports zero affected notes

### Requirement: A word note holds alternative spellings
A word note SHALL hold `variants`, a list of `{headword, inflections}`,
defaulting to empty. `inflections` has the same form as the note's own.
`variants` SHALL be a word-type field. Another type hides it and never deletes
it. Part of speech, senses, transcription and audio stay note-level and
describe the primary spelling.

#### Scenario: Saved and read back
- **WHEN** a word note is saved with `variants: [{headword: "å lyge", inflections: {presens: "lyger", preteritum: "løy", perfektum: "har løyet"}}]`
- **THEN** `GET /api/notes/<id>` returns exactly that `variants`

#### Scenario: Type change round trip
- **WHEN** a word note with one variant is changed to expression, saved, and changed back to word
- **THEN** the variant is still there

### Requirement: A sense with no pills and no examples is not stored
The system SHALL drop, on every write path, any sense whose `definition` holds
no pill in any language — a blank or whitespace-only pill counting as none —
and whose `examples` is empty. A `complement` or a `provider` SHALL NOT keep
such a sense. Dropping SHALL be silent and SHALL NOT make the write fail.

A sense that has examples SHALL be kept whatever its `definition` holds,
including `{}` — that is the shape the senses migration produced for a note
that had examples but no translations ("Word and expression notes hold their
meaning as senses").

#### Scenario: An empty sense is dropped on save
- **WHEN** a note is saved with senses `[{definition:{}, examples:[]}, {definition:{nb:["samles"]}, examples:[]}]`
- **THEN** the save succeeds and reading the note returns exactly one sense, `{definition:{nb:["samles"]}, examples:[]}`

#### Scenario: Blank pills are not pills
- **WHEN** a note is saved with a sense `{definition:{nb:["  "], en:[""]}, examples:[]}`
- **THEN** that sense is not stored

#### Scenario: A complement does not keep a sense
- **WHEN** a note is saved with a sense `{definition:{}, complement:"seg", examples:[]}`
- **THEN** that sense is not stored

#### Scenario: Examples keep a sense
- **WHEN** a note is saved with a sense `{definition:{}, examples:[{nb:"Vi samler oss."}]}`
- **THEN** that sense is stored with its example and an empty definition

#### Scenario: Every write path
- **WHEN** a merge, a replace, a move or an import would store a sense with no pills and no examples
- **THEN** that sense is not stored, and the operation itself succeeds
