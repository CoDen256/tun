# Spec Delta — norwegian-input

## ADDED Requirements

### Requirement: A provider's own headword is compared with parenthesised groups removed
The facility SHALL provide the comparison form used when a provider's stored headword is matched against a request's `headword`: every parenthesised group removed, then a leading `å `, a leading `en`/`ei`/`et`, surrounding whitespace, punctuation and letter case removed. A dictionary that records an optional complement in its oppslagsord (LEXIN's `stille opp (for)`) SHALL therefore match a query that omits it.

This applies to the **provider's** side only. The query's own reading is unchanged: `parse_query` continues to read a parenthesised group in the query as the `complement` (`inflections-afterfixes`), and that reading is not affected.

The rule SHALL NOT introduce any other partial match. Particles remain significant on both sides, and a provider headword carrying extra words outside parentheses SHALL NOT match.

#### Scenario: Optional complement in the stored headword
- **WHEN** a provider's headword is `stille opp (for)` and the request's headword is `stille opp`
- **THEN** they compare equal

#### Scenario: The particle still separates
- **WHEN** a provider's headword is `stille` and the request's headword is `stille opp`, or the reverse
- **THEN** they do not compare equal

#### Scenario: Extra words outside parentheses do not match
- **WHEN** a provider's headword is `stille opp noen` and the request's headword is `stille opp`
- **THEN** they do not compare equal

#### Scenario: The query's own parentheses are unchanged
- **WHEN** `/inflections` is called with `query: "glad (i)"`
- **THEN** `detected.complement` is still `i`, exactly as before
