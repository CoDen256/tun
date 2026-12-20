## MODIFIED Requirements

### Requirement: Deck metadata comes from the authoritative source for each deck
The system SHALL read stock deck metadata from the currently published bundle
and hub-managed deck metadata from the `decks` table, and SHALL NOT present a
deck that exists only in a stale local copy of a bundle as a real deck.

The system SHALL identify an occurrence's deck by deck **code**, resolved in a
defined order — the occurrence's stored deck code when it names a known deck,
otherwise the deck prefix of the occurrence's card id, otherwise its stored
deck title matched case-insensitively against known deck titles — and SHALL
NOT compare a deck title to a deck code anywhere. An occurrence that resolves
to no known deck SHALL be counted and reported rather than dropped silently or
allowed to fail the page.

#### Scenario: Deck families have been consolidated
- **WHEN** deck codes that existed in an earlier bundle no longer exist in
  `decks`
- **THEN** those codes do not appear as decks

#### Scenario: A hub-managed deck has published occurrences but never drawn
- **WHEN** a hub-managed deck has published occurrences but no entry in the
  account's pull state
- **THEN** it is shown with its published count and as not yet drawn

#### Scenario: Filtering the page to a deck
- **WHEN** the operator selects a deck in the page's deck filter
- **THEN** every panel and the occurrence table show that deck's occurrences,
  and the match count is non-zero for any deck the account actually holds

#### Scenario: An occurrence whose stored deck code is absent
- **WHEN** an occurrence carries no usable stored deck code
- **THEN** its deck is taken from its card id's deck prefix and it is counted
  under that deck

#### Scenario: An occurrence that matches no known deck
- **WHEN** an occurrence cannot be resolved to any known deck
- **THEN** the page still renders, and the number of such occurrences is
  reported in its provenance panel

### Requirement: The page reports its own provenance and limits
The system SHALL state, on the page, where its figures come from, which of them
correct previously-documented field semantics, which stored fields are
unreliable for this account, and which analyses are not possible from the
available data. Every figure, percentage, count and deck name the page
displays — in a chart, a tile, a heading or explanatory prose — SHALL be
derived from the account currently displayed. The page SHALL NOT display a
figure carried over from a design dataset.

#### Scenario: A stored field is invalid after a restore
- **WHEN** a document-level field holds a value produced by a restore rather
  than by study
- **THEN** the page does not present it as a fact, and says why

#### Scenario: An analysis requires history the account does not have
- **WHEN** an analysis would require more than one stored history entry
- **THEN** the page states that it is unavailable and what it would need,
  rather than omitting it silently

#### Scenario: Reading a panel's explanatory prose
- **WHEN** the operator reads a figure or a deck name inside a panel's heading
  or prose
- **THEN** that value equals the corresponding value computed from the
  displayed account, and changes when a different account is selected

## ADDED Requirements

### Requirement: A failing panel does not take the page down
The system SHALL render each panel independently, so that a panel which fails
to render is replaced by a readable error in its own place while every other
panel renders normally.

#### Scenario: One panel fails
- **WHEN** a single panel's rendering raises an error
- **THEN** that panel shows an error message and every other panel on the page
  is fully rendered

### Requirement: An account with no stored document produces a message
The system SHALL show an explanatory message when the selected account has no
stored progress document, and SHALL NOT render a blank page.

#### Scenario: Selecting an account that has never synced
- **WHEN** the operator selects an account with no stored document
- **THEN** the page states that there is no progress data for that account and
  the account selector remains usable
