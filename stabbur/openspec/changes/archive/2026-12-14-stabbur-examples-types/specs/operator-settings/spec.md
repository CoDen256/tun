# Spec Delta — operator-settings

## MODIFIED Requirements

### Requirement: Preferences are editable from a settings page
The settings page SHALL let the operator edit every preference it stores,
and SHALL persist each change as it is made.

Every change SHALL take effect on the page **immediately**, before the save
completes (optimistic). Each section or provider list SHALL show its own
inline save state: "Saving…" while a save is in flight, then "Saved", or an
error that names the failure. A save's response SHALL NOT revert or reorder
anything on the page that the operator changed after that save was sent. If
a save fails, the page SHALL say so and show the stored value again.

Provider order SHALL be presented as one draggable list per kind, with the
**Translations** kind shown as one list per configured target language,
labelled with its language, and with no generic translations list. A
provider SHALL be movable by dragging its handle with mouse or touch, and
with Arrow Up / Arrow Down while its handle has focus.

The **Examples** section SHALL carry, in this order: an **Expressions** group
— one on/off switch per examples provider able to return expressions,
under the hint "Expressions — Prefill puts every expression from these
providers on top"; an **Other examples** group — one "Prefill takes N"
stepper (0–10) per examples provider that returns more than expressions
(none for `dictcc_api`), under the hint "Other examples — how
many Prefill takes from each provider, below the expressions"; **Sentences
in the suggestion sheet**; and a line restating what Prefill will add with
the current values. It SHALL NOT carry "Providers to ask" or "Sentences per
provider". Defaults: expressions on for ordbokene, lexin, tatoeba and dictcc_api
and off for leipzig; counts ordbokene 2, kaikki 1, lexin 1, tatoeba 1, leipzig 0; a
provider without a stored value reads expressions off and count 0.

#### Scenario: A translations list per language
- **GIVEN** target languages en and de
- **WHEN** the operator opens Settings
- **THEN** Provider order shows "Translations · en" and "Translations · de" as separate draggable lists, and no unlabelled Translations list

#### Scenario: Reordering one language only
- **WHEN** the operator drags a provider to the top of the de list
- **THEN** that order is saved for de and the en list is unchanged

#### Scenario: A drop sticks immediately
- **WHEN** the operator drags a provider to a new position and releases it
- **THEN** it stays in that position and the list renumbers at once, the list shows Saving… then Saved, and after a reload the new order is still there

#### Scenario: Two quick drags
- **WHEN** the operator makes a second drag in the same list before the first save has completed
- **THEN** when both saves complete the list shows the order after the second drag, and so does a reload

#### Scenario: The examples controls say what they mean
- **WHEN** the operator opens Settings
- **THEN** the Examples section shows an expressions switch for ordbokene, lexin, tatoeba, leipzig and dictcc_api (none for kaikki), a "Prefill takes" stepper for ordbokene, kaikki, lexin, tatoeba and leipzig (none for dictcc_api), "Sentences in the suggestion sheet", and a line restating what Prefill adds; "Providers to ask" and "Sentences per provider" appear nowhere

#### Scenario: Defaults
- **WHEN** the operator opens Settings on a database whose example settings were never set
- **THEN** expressions are on for ordbokene, lexin, tatoeba and dictcc_api and off for leipzig, and the counts read ordbokene 2, kaikki 1, lexin 1, tatoeba 1, leipzig 0

### Requirement: The suggestion-sheet example count is an operator preference
The system SHALL store a **sheet sentence count**: how many non-expression
sentences the Examples suggestion sheet asks each enabled examples provider
for. It SHALL be between 1 and 10. When it has never been set, it SHALL read
as 5, or as the largest per-provider Prefill count if that is larger.

No per-provider Prefill count SHALL exceed the sheet sentence count. A save
that would break this SHALL be rejected with a readable error, and the
Settings page SHALL disable the stepper button that would break it, with a
note saying why.

#### Scenario: Default
- **WHEN** settings are read and the sheet sentence count has never been set, and the largest per-provider count is 2
- **THEN** the sheet sentence count reads 5

#### Scenario: Prefill cannot exceed the sheet
- **GIVEN** the sheet sentence count is 4 and ordbokene's Prefill count is 4
- **WHEN** the operator looks at ordbokene's stepper
- **THEN** its + button is disabled and the row explains that it can't exceed the sheet's 4

#### Scenario: The API refuses an inconsistent pair
- **WHEN** a settings update would set a provider's Prefill count above the sheet sentence count
- **THEN** it is rejected with a client error and nothing is stored
