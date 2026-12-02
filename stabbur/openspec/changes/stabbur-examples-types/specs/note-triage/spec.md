# Spec Delta — note-triage

## MODIFIED Requirements

### Requirement: Example prefill adds new sentences to the ones already there
Prefill SHALL NOT skip the examples field because it already holds
sentences. It SHALL take, in the Examples provider order, every expression
of each provider whose Expressions switch is on, then the first N
non-expression candidates of each provider (N = that provider's Prefill
count, counted before de-duplication), and **append** each one the note does
not already hold, after the existing rows, in that order. Existing rows
SHALL NOT be changed or reordered.

Two sentences SHALL be treated as the same when they are equal after
trimming, collapsing internal whitespace, lower-casing, and removing
trailing terminal punctuation and closing quotes.

The examples field SHALL count as filled, and SHALL show provenance for this
run's providers, only when at least one sentence was added.

Force prefill SHALL continue to replace the field's sentences with a fresh
set rather than append.

#### Scenario: Appending to an existing example
- **GIVEN** a note with one example the operator typed, expressions off everywhere, and ordbokene's count 2 with two other sentences returned
- **WHEN** the operator presses Prefill
- **THEN** the note has three example rows: the typed one first and unchanged, then the two new ones

#### Scenario: Nothing is repeated
- **GIVEN** a note whose examples were filled by an earlier prefill
- **WHEN** Prefill runs again with the same settings
- **THEN** no example row is added, and the toast does not count examples as filled

#### Scenario: A differently-cased or punctuated copy is a duplicate
- **GIVEN** a note holding the example `komme seg opp`
- **WHEN** a provider returns `Komme seg opp.` and Prefill runs
- **THEN** no new row is added for it

#### Scenario: Force prefill still replaces
- **GIVEN** a note with three examples
- **WHEN** the operator chooses Force prefill
- **THEN** the examples field holds only the freshly fetched sentences

#### Scenario: Expressions on top
- **GIVEN** a note with no examples, expressions on for ordbokene and lexin, counts ordbokene 1 and lexin 1
- **WHEN** the operator prefills
- **THEN** all ordbokene expressions come first, then all lexin expressions, then ordbokene's first other example, then lexin's
