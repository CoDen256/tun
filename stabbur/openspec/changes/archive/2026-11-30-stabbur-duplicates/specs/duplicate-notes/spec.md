# duplicate-notes Specification

## Purpose
Detect notes that are the same lexical item written twice, warn about them
loudly while authoring, and list them all in one place so they can be merged.

## ADDED Requirements

### Requirement: Identical notes are defined strictly
Two notes SHALL be *identical* when they are not deleted, have the same
`type` and the same `source_lang`, and at least one holds:
- their **normalised texts are equal** — normalisation lowercases, removes a
  leading `å`, a leading article (`en`, `et`, `ei`, `den`, `det`), a trailing
  `seg`, and punctuation, and collapses whitespace; or
- one note's normalised text equals a **surface form in the other's
  inflection table**, excluding the `article` entry.

Notes of different types SHALL NOT be identical, whatever their text. The
identical signal is separate from the existing similar-notes signals, which
are unchanged.

#### Scenario: Article and infinitive marker ignored
- **WHEN** word notes "et hus" and "hus" both exist
- **THEN** they are identical

#### Scenario: Reflexive particle ignored
- **WHEN** word notes "å vaske" and "vaske seg" both exist
- **THEN** they are identical

#### Scenario: An inflected form of another note
- **GIVEN** word note "hus" whose inflections contain "huset"
- **WHEN** word note "huset" exists
- **THEN** "hus" and "huset" are identical

#### Scenario: Different type
- **WHEN** a word note "hus" and an expression note "hus" exist
- **THEN** they are not identical

### Requirement: The editor warns loudly when an identical note exists
In every editor context (triage, note detail, new note) the editor SHALL
show a large warning banner above the fields whenever at least one identical
note exists. The banner SHALL name only the identical notes' texts (the
first ones, then a "+N" count) — nothing else.

Activating the banner SHALL open a popover on desktop and a bottom sheet on
phone listing, per identical note: text, status, type, part of speech, first
translation, the reason in plain words, and two actions — **Open** (new tab)
and **Merge…** (the existing merge sheet for that note).

The banner SHALL be a warning only: Save and Mark ready stay enabled and
behave unchanged. On a new note the banner SHALL appear as soon as the typed
text makes a note identical, without saving first.

#### Scenario: Draft duplicates a ready note
- **GIVEN** ready word note "hus" exists
- **WHEN** the operator opens draft word note "huset"
- **THEN** a warning banner reading "Already exists: hus" is shown above the fields

#### Scenario: Details only on demand
- **WHEN** the operator clicks the banner
- **THEN** a popover lists "hus" with its status, type, POS, first translation, the reason "'huset' is a form of 'hus'", and Open / Merge… buttons

#### Scenario: Not blocking
- **GIVEN** the banner is shown
- **WHEN** the operator marks the note ready and saves
- **THEN** the note is saved as ready

#### Scenario: No identical note
- **WHEN** the operator opens a note with no identical note
- **THEN** no banner is rendered

### Requirement: A Duplicates page lists every group of identical notes
stabbur SHALL have a **Duplicates** page, reachable from the top nav, that
lists every group of mutually identical notes (connected by the identical
relation). The header SHALL state the group count and how many groups hold
two or more ready notes.

Groups with two or more `ready` notes SHALL be listed first under "Ready
duplicates", the rest under "With drafts". Each group SHALL show its
normalised key, type, member count and ready count, and each member's text,
status, part of speech, translations, audio presence, IPA and last update,
with an **Open** link. Each group SHALL offer **Merge…**, which opens the
merge sheet for the group: the operator picks the survivor, then merges the
other members into it one at a time.

There SHALL be no control to dismiss a group; a group disappears only when
merging or editing removes the identity.

#### Scenario: Ready duplicates first
- **GIVEN** ready notes "hus" and "huset", and drafts "bok" and "boka"
- **WHEN** the operator opens Duplicates
- **THEN** the "hus" group is listed under "Ready duplicates" above the "bok" group under "With drafts"

#### Scenario: Group gone after merge
- **WHEN** the operator merges a two-note group
- **THEN** that group no longer appears on the Duplicates page

#### Scenario: Nothing to show
- **WHEN** no identical notes exist
- **THEN** the page reads "No duplicates found."
