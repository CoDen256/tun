## ADDED Requirements

### Requirement: Word and expression notes hold their meaning as senses
The system SHALL store a word or expression note's meanings as `senses`, an
ordered array of sense items, each:
- `definition`: an object keyed by language (`nb`, `en`, `de`), each value
  one string; a sense with examples only (the migration of a note that had
  examples but no translations, SM10) has `definition: {}`, so no language
  need be present. Every language key present is kept and shown — a code is
  lowercased and trimmed on migration.
- `complement`: an optional string (e.g. `for`)
- `examples`: an ordered array of `{nb, en?, de?}`
- `provider`: an optional string naming where the sense was taken from

There SHALL be no note-level complement column.

#### Scenario: A sense with its own examples
- **WHEN** a word note `stille opp` is saved with one sense `{definition:{nb:"møte fram", en:"to turn up"}, complement:"for", examples:[{nb:"hun stilte opp for laget"}]}`
- **THEN** reading the note returns exactly that sense, with that example inside it

#### Scenario: Two senses, different complements
- **WHEN** a note has two senses, only the first carrying `complement:"for"`
- **THEN** the second sense is returned with no `complement`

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

## MODIFIED Requirements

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

## REMOVED Requirements

### Requirement: Examples are a list of separate sentences
**Reason**: Examples now live inside the sense they illustrate, or in the
unsorted tray (D171, SM1/SM3).
**Migration**: The senses migration moves them (see "The senses model is
migrated in exactly once").
