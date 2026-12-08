## Context

> ## AMENDED 2026-12-08 by smia's `ipa-afterfixes` — read before building
>
> `/ipa`'s contract changed after this change was written. Every point below
> overrides what this change says; see
> `smia/openspec/changes/ipa-afterfixes/` for the rationale.
>
> 1. **Tone marks are `¹` and `²`, not `'` and `"`** (PA1). Every expected
>    literal in this change's acceptance (`"tœmːər`, `'tɑː 'poː`, `'seː`,
>    the `' …` placeholder) must be re-read in the new notation.
> 2. **`tokens` no longer exists** (PA6). The read-only per-token table in
>    S3/S4 and task 1.6 has **no data source** and must not be built. The
>    accepted mockup `mockups/stabbur-ipa-panel.html` still draws it — that
>    part of the mockup is void. **Nothing else in the mockup changes**, and
>    it was deliberately NOT redrawn by an agent: the operator accepted it,
>    so the operator decides what replaces that panel region (or whether it
>    simply disappears).
> 3. **A phrase candidate now carries `pos`** (PA4), like every single-word
>    candidate. The PoS badge logic applies to phrase rows too.
> 4. **A parenthesised complement is absent from the transcription** (PA5).
>    `ta (på)` yields `¹tɑː` — the old `'tɑː (pɔ)` shape is gone, so no
>    display path should expect parentheses inside an `ipa` string.
> 5. **A phrase carries one computed accent, per dialect** (PA3):
>    `ta opp` is `²tɑː ɔpː` in standard/east/central and `tɑː ˈɔpː` in
>    west/southwest/north. Candidates across dialects legitimately differ in
>    where the mark sits; this is not a bug to normalise away.
> 6. **`lemma` is a rejected request field** (PA8) — never send it.


This is the stabbur half of smia's `smia-provider-unification`. smia's design (P1–P5) owns
the response shape. This file records only what stabbur does with it.

## Decisions

### S1 — stabbur takes `[0]` and never decides
For the transcription, stabbur:
- sends `{query, lang, provider, pos}`, where `pos` is the note's part of speech,
  and for a noun with an article prefixes that article to `query` (the gender hint —
  smia orders on it, D2b);
- uses smia's order as the priority;
- does no sorting, stripping, assembling or PoS parsing of IPA.

### S2 — Ordered dialect preference, dialect-major Prefill walk
The operator orders the six dialects in settings, and **switches individual dialects
off** (added 2026-12-06). The default is smia's fixed order, all six on:
standard, east, southwest, west, central, north.

A dialect switched **off** is not rendered in the sheet at all and is skipped by the
walk. It does **not** appear on the muted "no data" line either: "off" is the
operator's choice and "no data" is the provider's, and the two must not look alike.
Switching every dialect off is allowed — each provider box then says so explicitly
and Prefill fills nothing. (This follows the provider-order list's existing
enabled/disabled idiom, where a disabled provider is excluded from both the panel
and the walk.)

Prefill walks **dialect-major**:

```
for dialect in preference, skipping dialects switched off:
  for provider in the provider order (strict, as today):
    take the first non-partial candidate whose `dialect` is that dialect
```

The strict provider-order rule of today's Prefill still applies inside each dialect.
A `partial: true` candidate is never auto-picked.

### S3 — Using a candidate replaces the field
Phrase assembly is smia's job, so the transcription field is always filled by
**replacing**. Removed:
- appending a single token's transcription;
- client-side assembly with the `…` gap;
- the `asm` row;
- the per-word token rows.

smia's read-only `tokens` breakdown may be shown under a phrase candidate. Its exact
layout is set by the pending mockup.

### S4 — Display (locked 2026-12-06)
- The transcription is shown exactly as stored, without the added `/…/`.
- Each candidate's `pos` list and `place` are visible to the operator.
- **`notation` is never displayed** (operator, 2026-12-06). The field stays in
  smia's response and still orders a phonetic transcription ahead of a phonemic
  one inside a dialect (ipa-api), but the words "phonetic"/"phonemic" appear
  nowhere in the panel — the operator reads the IPA itself, and the label only
  adds noise to a row. This narrows the backlog item "let's provide the type of
  ipa, phonetic or phonemic, providers differ on it": smia provides it, stabbur
  does not show it.
- **Provider-major** (operator's choice over dialect-major and over
  dialect-major-with-a-provider-filter): one box per provider, as in every other
  sheet, with **dialect sections inside each box**. The existing per-provider
  controls (name, count, rerun/override) stay where they are. Dialects a provider
  has no data for are summarised on one muted line (`central · north — no data`)
  rather than given empty sections.

  Rationale: it keeps the IPA sheet structurally identical to translations,
  examples and audio, and keeps provider on/off and rerun where the operator
  already reaches for them. Prefill still walks dialect-major (S2) — the walk
  order and the display order are deliberately different, and that is fine: the
  walk is about which single value to take, the display about reading a word's
  pronunciations per provider.
- stabbur groups the flat `candidates` list by each candidate's `dialect` and
  renders the sections from its own dialect list (smia omits a dialect it has
  no data for — unification review, 2026-12-06).
- **Identical transcriptions are never collapsed** (operator, 2026-12-06, after
  comparing both treatments in the mockup): every dialect with data gets its own
  section and its own row, even when the string is identical — `se` shows six
  `'seː` rows inside nst's box. The panel's shape therefore never changes
  between words, and the client never merges what smia deliberately kept
  separate.
- Everything visible follows `mockups/stabbur-ipa-panel.html`, implemented 1-1.
  Accepted alongside it: a non-matching PoS badge is **kept but muted** rather
  than hidden (PoS orders, never filters); the field's placeholder is `' …`, with
  no `/…/` anywhere in the display; a partial candidate carries a warn-coloured
  `… partial` badge; smia's `tokens` breakdown is a read-only table with no
  per-token action.

### S5 — Deliberate reversals (operator, 2026-12-02)
`stabbur/CLAUDE.md` records two rules this change reverses on purpose. Neither is a
bug fix.
- **"The suggest panel's Use on an IPA candidate APPENDS"** (`stabbur-triage-queues`
  D6). This goes because assembly moved to smia. Merge's "Take IPA" still REPLACES, so
  the two gestures are now consistent.
- **"No `pos` parameter is ever sent to smia. The ordering is stabbur's own"**
  (`stabbur-triage-queues` D5). This goes for IPA now. Translations and audio follow
  when those types are designed. *Never a filter* stays.

`stabbur/CLAUDE.md` is updated in the same build (task 1.7).

### S6 — Existing transcriptions are migrated to the new notation (operator, 2026-12-02)
A one-time, **notation-only** migration over every note's `transcription`:
- remove `/…/` and `[…]` delimiters and syllable dots;
- turn the superscript tone digits `¹`/`²` into `'`/`"`, placed at the `ˈ` position or
  before the first syllable;
- turn grave/circumflex tone accents into `'`/`"`, and remove every tone diacritic;
- keep `ˈ` where no tone is known, and keep `ˌ`.

The segments are never changed, and no note is re-looked-up from a provider. The rules
are smia's (smia-provider-unification P4/P6). stabbur does **not** re-implement them:
the script sends each value to smia's `POST /ipa/normalize` and writes back what it
returns, so one implementation serves new lookups and old data alike.

It runs as a **dry run first**, listing note id, before and after for every value that
would change, and an `--apply` step afterwards. Both go in OPERATOR-CHECKLIST. The
daily backup is the rollback. Values the normaliser leaves unchanged are not touched
(no write, no `updated_at` bump).

## Open Questions

None. The panel layout was settled 2026-12-06 (S4, with
`mockups/stabbur-ipa-panel.html`).
