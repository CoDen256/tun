# Design — smia-pure-client

Settled with the operator in the design session of batch
`shadow-smia-pronunciation`, one type at a time. The smia contract these
decisions consume is `smia/openspec/changes/provider-contract-unify`
(design D1–D4, translations T1–T6).

## Translations (locked 2026-12-02)

### S1 — what stabbur sends

`POST /api/enrich/translations` (pass-through) with `{text, from, to,
provider, pos?, gender?}`:
- `text` — unchanged (`defaultQuery`: the note's text);
- `pos` — the note's part of speech when set;
- `gender` — for a `substantiv` note, from its inflections' `article`
  (`en` → `m`, `ei` → `f`, `et` → `n`, `en/ei` → `m/f`); omitted
  otherwise. smia also reads an article written in `text` itself.

Because the gender comes from inflections, a noun note's translations
step in Prefill waits for inflections as well as part of speech when the
note has no article yet (the order the existing spec already gives pos).

### S2 — the sheet

Implements `mockups/translations-sheet.html` 1-1:
- one box per provider (unchanged), languages grouped inside;
- **one row per smia candidate**, in smia's order, `text` shown whole and
  never split on `/` or anything else;
- a PoS badge from the candidate's `pos` using stabbur's `POSAB`
  abbreviations, with `gender` inside it for nouns (`subst · m`,
  `subst · m/f`); the badge is highlighted when it equals the note's PoS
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
following one with the same `pos` and `gender` (smia keeps groups
contiguous, provider-contract-unify D4) — appended in smia's order, each
as its own row;
a candidate whose text is already on the note for that language is
skipped. Force prefill replaces that language's rows with the picked set
(existing "replace only once a replacement is in hand" rule kept).

### S4 — removed client logic

`splitAlternatives` (translations path), `contextPosTag`,
`POS_TAG_ALIASES`, `normalizePosTag` and `orderByPos` for translations —
smia now orders and tags. Audio still uses `orderByPos` until the TTS
design lands; whatever no caller uses after all kinds are designed is
deleted then.
