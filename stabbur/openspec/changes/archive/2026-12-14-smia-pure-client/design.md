# Design — smia-pure-client

Settled with the operator in the design session of batch
`shadow-smia-pronunciation`, one type at a time. The smia contract these
decisions consume is `smia/openspec/changes/provider-contract-unify`
(design D1–D4, translations T1–T6).

## Translations (locked 2026-12-02)

### S1 — what stabbur sends

`POST /api/enrich/translations` (pass-through) with `{query, lang_from,
lang_to, provider, pos?}`:
- `query` — the note's text, with its **article prefixed** for a
  `substantiv` note that has one in its inflections (`fyr` → `en fyr`).
  That article *is* the gender hint: there is no `gender` request field
  (smia D2b, locked 2026-12-06). stabbur computes no gender mapping of any
  kind;
- `pos` — the note's part of speech when set.

Because the article comes from inflections, a noun note's translations
step in Prefill waits for inflections as well as part of speech when the
note has no article yet (the order the existing spec already gives pos).

*(Field names: `query`/`lang_from`/`lang_to` replace `text`/`from`/`to`
across every kind — smia D2c.)*

### S2 — the sheet

Implements `mockups/translations-sheet.html` 1-1:
- one box per provider (unchanged), languages grouped inside;
- **one row per smia candidate**, in smia's order, `text` shown whole and
  never split on `/` or anything else;
- a PoS badge from the candidate's `pos` **list** using stabbur's `POSAB`
  abbreviations joined ` / `, with the candidate's `gender` — an article —
  inside it for nouns (`subst · en`, `subst · en/ei`); the badge is
  highlighted when the note's PoS appears in the list
  (the existing `.pm` match style), outlined otherwise;
- `context` muted beneath the text;
- **no "best"/star marker**;
- one **Use** per row: appends `{lang, text}` as a new translation row
  (existing behaviour: never extends a row); a row whose text is already
  on the note for that language shows as used.

### S3 — Prefill

Per target language, walking that language's provider order (unchanged),
the first provider that answers with candidates supplies **every candidate
in smia's leading group** — the first candidate and every immediately
following one with the same `pos` list and `gender` (smia keeps groups
contiguous, provider-contract-unify D4) — appended in smia's order, each
as its own row;
a candidate whose text is already on the note for that language is
skipped. Force prefill replaces that language's rows with the picked set
(existing "replace only once a replacement is in hand" rule kept).

### S4 — removed client logic

`splitAlternatives` (translations path), `contextPosTag`,
`POS_TAG_ALIASES`, `normalizePosTag` and `orderByPos` for translations —
smia now orders and tags. Audio keeps `orderByPos` until
`stabbur-tts-audio`, which deletes all four outright (its SA4).

### S5 — what `sense` and `context` mean here (clarified 2026-12-06)
`sense` identifies **which Norwegian meaning** the candidate translates
(dict.cc's Norwegian-side `[…]` label, LEXIN's definition); it is part of
smia's grouping key and is stored in the note text in brackets.
`context` is **non-identifying display text** about the translation shown
— target-side gender and notes, register labels — never grouped on, never
stored.
