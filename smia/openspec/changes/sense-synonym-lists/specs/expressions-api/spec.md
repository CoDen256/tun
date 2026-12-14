# Spec Delta

## MODIFIED Requirements

### Requirement: kaikki serves the derived terms of the word's own entries
For `provider=kaikki`, the candidates SHALL be the `derived` items of the entries whose word equals `headword`. No containment search over other headwords SHALL be made.
- A **multi-word** `derived` item (one that contains `headword` as whole words and is not `headword` itself) that is itself a kaikki entry SHALL be filled from that entry by the `/definitions` kaikki item rules. It carries the entry's `pos` when that is a canonical value, and no `pos` for `phrase` or `proverb`.
- Any other `derived` item — including a single-word compound or derivation that has a kaikki entry of its own (`loddrett`, `vannrett`, `godta`) — SHALL be a bare candidate.
- Duplicates SHALL collapse to the richest form.
- A candidate whose text does not contain `headword`, or an inflected form of it, case-insensitively as a word or inside a compound, SHALL NOT be returned. Text from ` = ` onward SHALL be removed (`sense-synonym-lists` SY4).

#### Scenario: Derived entry filled in
- **WHEN** `POST /expressions {query:"rett", provider:"kaikki"}` is called
- **THEN** `rett og slett` is a candidate with `pos: "adverb"` and an item whose `definition.en` is `plainly and simply, quite simply`, and `loddrett` and `vannrett` are bare candidates

#### Scenario: Not listed, not returned
- **WHEN** the same call is made
- **THEN** `holde tunga rett i munnen` is not a candidate

#### Scenario: English glosses are not expressions
- **WHEN** `POST /expressions {query:"falle", lang:"nb", provider:"kaikki"}` is called
- **THEN** none of `fall`, `fallen`, `ramshackle`, `noen`, `be discontinued`, `break down`, `turn out well` is a candidate, `forfalle` and `falle bort` are, and `falleferdig` is a candidate with no ` = ` in its text
