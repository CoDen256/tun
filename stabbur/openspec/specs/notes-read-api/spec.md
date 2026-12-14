# notes-read-api

## Purpose

TBD — defines the read-only API downstream consumers use to pull ready
notes, including filtering and the one-directional, contract-bound response
shape.

## Requirements

### Requirement: Only ready notes are returned
The system SHALL exclude any note with `status=draft` from the read API's
results, regardless of other filter parameters.

#### Scenario: A draft note is never returned
- **WHEN** the read API is queried with filters that would otherwise match a
  `status=draft` note
- **THEN** that note is excluded from the response

### Requirement: Filterable by source language and update time
The system SHALL support filtering results by `source_lang` and by a
`since` timestamp, with both parameters optional.

#### Scenario: Filtering by source language
- **WHEN** the read API is queried with `source_lang=no`
- **THEN** only notes with that `source_lang` are returned

### Requirement: The response is one-directional — no acknowledgment mechanism
The system SHALL NOT provide any endpoint, field, or mechanism for a caller
to report back which notes it consumed or what it did with them.

#### Scenario: A consumer has no way to mark notes as processed
- **WHEN** a caller has pulled and processed some notes
- **THEN** there is no API call available to inform stabbur of that fact,
  and stabbur's own state is unaffected by the pull having happened

### Requirement: The response shape matches the documented contract exactly
The system SHALL return each note with exactly the fields of the documented
read contract (D-N4), amended three times:
- by `stabbur-editor-redesign`: `examples` replaced `context_text`;
- by `stabbur-senses-model`: `headword` replaces `lemma`, `senses` and
  `unsorted_examples` replace `examples`, and a word note's `translations`
  is always empty;
- by `senses-editor-rehaul`: each `senses[].definition[lang]` is an array of
  strings, not one string (D173).

No other field is renamed, omitted or added. This change is BREAKING for
the Mjølnir builder, a break the operator accepted (SM11, D173).

#### Scenario: A consumer built against the documented shape
- **WHEN** a consumer parses the read API's response using the documented field names and types
- **THEN** every field is present with the documented name and type, `senses` is an array of sense items whose `definition` values are arrays of strings, `unsorted_examples` is an array of `{nb, en?, de?}`, and no `lemma`, `examples` or `context_text` field is present
