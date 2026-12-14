# Spec Delta

## MODIFIED Requirements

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
