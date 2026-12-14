# Spec Delta — norwegian-input

## ADDED Requirements

### Requirement: One reading of a query's article, infinitive marker, particle and complement
Every kind SHALL read `query` with one parser, following the stabbur note-text convention:
- a leading `å` SHALL signal `verb`;
- a leading `en`, `ei`, `et` or `en/ei` SHALL signal `substantiv` and SHALL be kept, as typed, as the query's article;
- a parenthesised part SHALL be the query's **complement** (a preposition or any optional extra). It SHALL NOT be used for lookup;
- everything after the first word, outside parentheses, SHALL be the **particle** (one or more words, e.g. `seg ned`). A query with a particle SHALL signal `verb`, with or without `å`;
- no fixed particle word list SHALL decide what is a particle.

#### Scenario: Particle and complement
- **WHEN** the query is `å stille opp (med)`
- **THEN** it reads as verb, bare word `stille`, particle `opp`, complement `med`

#### Scenario: Multi-word particle
- **WHEN** the query is `å legge seg ned`
- **THEN** the particle is `seg ned`

#### Scenario: Particle verb without å
- **WHEN** the query is `ta opp`
- **THEN** it reads as verb, bare word `ta`, particle `opp`

#### Scenario: Complement on an adjective
- **WHEN** the query is `glad (i)`
- **THEN** it reads with bare word `glad`, complement `i`, no particle and no part of speech

#### Scenario: en/ei prefix accepted
- **WHEN** the query is `en/ei bok`
- **THEN** it reads as substantiv, bare word `bok`, article `en/ei`
