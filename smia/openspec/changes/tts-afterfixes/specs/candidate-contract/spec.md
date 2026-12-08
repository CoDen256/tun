# Spec Delta — candidate-contract

## MODIFIED Requirements

### Requirement: Gender is display-only, spelled as an article
A candidate describing a Norwegian noun MAY carry `gender` as a **list of articles**, each element one of `en`, `ei`, `et`, or `en/ei` when a single entry takes either — the same list shape `pos` uses, for the same reason (one answer can serve several entries, and a caller must not branch on the shape). A single-gender candidate carries a one-element list; a candidate whose contributing entries disagree carries one element each. It is display-only: callers show it, joining with ` / ` for display, and SHALL NOT group, filter or re-order on it. smia MAY order on gender internally. No kind SHALL report gender as `m`/`f`/`n`, and no kind SHALL report it as a pre-joined string.

**Exception — `/inflections`:** an `/inflections` candidate SHALL NOT carry `gender`; a noun's gender is its `paradigm.article` (and the article in its `headword`), its one carrier (operator, 2026-12-07, `inflections-afterfixes` AF3).

**Exception — `/tts`:** a `/tts` candidate SHALL NOT carry `gender` either. It is derivable from what the candidate already shows — the `{article}` inside `senses`, or the article inside `transcript` — so a separate field would repeat it (operator, 2026-12-08, `tts-afterfixes` TA6). smia still derives it internally to order candidates. The `m`/`f`/`n` prohibition is **unchanged and unqualified**: `/tts`'s `senses` strings carry `{en}`/`{ei}`/`{et}`/`{en/ei}`, never the source's own marks.

#### Scenario: One gender vocabulary
- **WHEN** any candidate reports a gender
- **THEN** it is a list, and every element is one of `en`, `ei`, `et`, `en/ei`

#### Scenario: Inflections and tts carry none
- **WHEN** `/inflections` or `/tts` returns a candidate
- **THEN** it carries no `gender` key

#### Scenario: A source gender mark never reaches a payload
- **WHEN** dict.cc marks an entry `{m}` or `{n}`
- **THEN** every place it surfaces — including a `/tts` `senses` string — spells it `{en}` or `{et}`

## ADDED Requirements

### Requirement: Dialect is one vocabulary across every kind
A candidate that attributes its answer to a Norwegian dialect SHALL report it
as `dialect`, one of `standard`, `east`, `southwest`, `west`, `central`,
`north` — the same six values, from the same mapping table, on every kind
that has dialect data (`/ipa`, `/tts`). A recording town is a separate
`place` field and SHALL NOT be used as a dialect value.

A kind SHALL NOT carry a dialect inside another field: a speaker field means
the **speaker**, not the region. A provider with no dialect information SHALL
omit both fields rather than inventing a value.

#### Scenario: One table, two kinds
- **WHEN** `/ipa` and `/tts` both report a candidate recorded in Bergen
- **THEN** both carry `dialect: "west"` and `place: "Bergen"`

#### Scenario: A speaker field holds a speaker
- **WHEN** dict.cc names the speaker `mtbboy1993` and no dialect is assigned to them
- **THEN** that is the candidate's `voice`, and the candidate carries no `dialect`

### Requirement: A candidate may describe audio it has not fetched
A kind that returns audio MAY return a candidate whose audio has **not** been
downloaded. Such a candidate SHALL carry `audio: true` and SHALL NOT carry
`sha256`; a candidate whose audio has been fetched SHALL carry `sha256`. A
caller distinguishes the two by the presence of `sha256`, never by guessing.

This keeps a provider's full offering visible without paying to download all
of it, and is the shape `/examples` already uses for dict.cc recordings.

#### Scenario: Two shapes, told apart by sha256
- **WHEN** `/tts` returns an exact match and a superset match in one response
- **THEN** the exact one carries `sha256` and no `audio` key, and the superset carries `audio: true` and no `sha256`
