## ADDED Requirements

### Requirement: Prefill settings cover the gate, automatic continue and stages
Settings → Prefill SHALL offer:
- Prefill on open, separately for Triage and Note editor;
- an Inflection gate toggle (default on);
- Continue automatically, per context, Off or 1–30 seconds (default Off),
  always visible;
- a Stage 1 / Stage 2 choice for definitions, IPA, audio and expressions
  (default Stage 2), with inflections shown fixed at Stage 1.

#### Scenario: Defaults
- **WHEN** settings have never been saved
- **THEN** both Continue automatically controls read Off and every kind reads Stage 2

### Requirement: Definitions settings cover order, languages, grouping and caps
Settings → Definitions SHALL list each definitions provider with:
- a drag handle (order);
- an on/off switch;
- a chip per language it returns, each toggleable.

Below the list it SHALL offer:
- the sheet grouping, Provider (default) or PoS;
- Prefill N senses and M examples per sense.

An unticked language SHALL be hidden in that provider's sheet box and SHALL
NOT be taken by Use, merge or Prefill.

#### Scenario: Dropping German from dict.cc
- **WHEN** dict.cc's `de` chip is unticked
- **THEN** the dict.cc box in the sheet shows no German lines and a sense taken from it has no `de`

#### Scenario: PoS grouping
- **WHEN** grouping is set to PoS on a verb note
- **THEN** the sheet shows one box per PoS·gender with the verb box first, each row marked with its provider

### Requirement: IPA and audio each have their own dialect, provider and link lists
Settings → IPA SHALL offer:
- a drag-ordered list of the six dialects with on/off (default order
  standard, east, southwest, west, central, north);
- a drag-ordered provider list with on/off.

Settings → Audio SHALL offer:
- the same six dialects plus Unassigned (default last), each with on/off;
- a provider list with on/off;
- a link-provider list (forvo, filmot) with on/off.

The two dialect lists SHALL be independent.

#### Scenario: Independent lists
- **WHEN** `west` is moved to the top of the audio dialect list
- **THEN** the IPA dialect list is unchanged
