## MODIFIED Requirements

### Requirement: The Audio sheet renders smia's candidates without parsing them
Each `/tts` candidate SHALL be one row showing the phrase that was read
**once** — the candidate's `context` when it has one, else the sheet's
query — with `sense` and `voice` on a muted sub-line beneath it. The row
SHALL NOT print the phrase a second time in the sub-line. A part-of-speech
badge SHALL be built from the candidate's `pos` list using stabbur's
abbreviations joined with ` / `, with the candidate's `gender` — a list of articles, joined ` / ` for
display — appended when any of its readings is a noun,
highlighted when the note's part of speech appears in the list; a candidate
with no `pos` SHALL render no badge. The client SHALL NOT derive a part of
speech from `context`, map provider tags, or re-order candidates.

#### Scenario: A recording shared by three parts of speech
- **GIVEN** a note `rett` with part of speech `adjektiv`
- **WHEN** the Audio sheet is opened and dict.cc answers with one candidate whose `pos` is `[substantiv, adverb, adjektiv]`, `gender` `["en"]`, `sense` `riktig / direkte / domstol` and `voice` `mtbboy1993`
- **THEN** the row shows `rett` once, a highlighted badge reading `adv / adj / subst · en`, and the sub-line `riktig / direkte / domstol · mtbboy1993`

#### Scenario: A word-level candidate shows no badge
- **WHEN** a kaikki candidate with no `pos` is rendered
- **THEN** the row carries no part-of-speech badge, and its sub-line carries only the dialect when the candidate has one

#### Scenario: The phrase is not printed twice
- **WHEN** a candidate carries both a `context` and a `voice`
- **THEN** the phrase appears in the headline and not in the sub-line

### Requirement: Prefill pauses after identification when two-stage prefill is on
With two-stage prefill enabled, Prefill SHALL run the identification
lookups (always `/inflections`, plus any kind the operator assigned to
stage 1) and then SHALL pause, showing what was detected, a **Continue
prefill** control and a countdown of the configured delay. Stage 2 SHALL
start when the control is used or when the countdown expires. Editing the
note's part of speech or its article SHALL restart the countdown. With the
setting off, Prefill SHALL behave as it does today.

#### Scenario: The countdown releases stage 2
- **WHEN** Prefill is started on a note with two-stage prefill on and the operator does nothing
- **THEN** the paradigm, lemma, part of speech and gender fill first, the strip counts down, and IPA, translations, examples and audio begin filling when it reaches zero

#### Scenario: Correcting the identification restarts the countdown
- **WHEN** the operator changes the part of speech while the countdown is running
- **THEN** the countdown restarts from the configured delay and the strip says so, and no stage-2 lookup has run

#### Scenario: Continue skips the wait
- **WHEN** the operator presses Continue prefill during the countdown
- **THEN** stage 2 starts immediately

#### Scenario: Off is today's behaviour
- **WHEN** two-stage prefill is off and Prefill is started
- **THEN** no strip appears and every kind runs as it does today

### Requirement: Lemma shows its provenance
The Lemma field SHALL carry the provenance tag the other prefilled fields
carry, naming what filled it.

#### Scenario: Stage 1 fills the lemma
- **WHEN** the identification stage fills the lemma from `detected.lemma`
- **THEN** the Lemma field shows a provenance tag naming the provider
