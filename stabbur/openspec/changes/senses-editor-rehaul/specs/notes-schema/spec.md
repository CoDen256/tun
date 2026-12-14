# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
