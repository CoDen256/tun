> **SUPERSEDED (2026-12-10) by `stabbur-senses-model`** — written against the pre-afterfixes smia contract; do NOT build. Kept for its record; anything still valid is carried over explicitly in `stabbur-senses-model/design.md`.

# smia-pure-client

Batch `shadow-smia-pronunciation`, package **smia provider data, PoS
ownership & responses** (D161 workflow, `docs/15-agentic-workflow.md`).
The stabbur half of the package. It consumes the contract defined by
`smia/openspec/changes/provider-contract-unify`, **which builds first**.
Per the batch manifest, the archived `stabbur ui` / `stabbur small fixes`
packages already landed, so this rebases on their `ui.js`.

Backlog items this change serves, verbatim:

> [rehaul] make stabbur not solve most of the problems of particular smia providers, and move the logic to smia and make stabbur just the pure ui client of smia, reducing the logic it takes to properly fill the tokens:

> [bug] maybe we should move the PoS picking logic to smia, since each providers know how to pick their PoS, at least order them in the result .

> [ux] multiple en/de from same provider feks. å rense

(Further kinds are added as the design session resolves them.)

## Why

stabbur's `ui.js` compensates for raw provider data: `splitAlternatives`
splits every `/`, `contextPosTag` + `POS_TAG_ALIASES` regex-parse an
English `[noun]` tag out of `context`, `orderByPos` re-orders, and Prefill
takes the first row. smia now does all of that per provider and orders the
candidates so that its leading group is what to take, so stabbur drops the compensating code and
shows smia's candidates as they are.

## What changes — translations (locked 2026-12-02)

- Every `/translations` lookup sends the note's `pos`, and for a noun with
  a known article prefixes that article to `query` — which is the gender
  hint; there is no `gender` field. Request fields are
  `query`/`lang_from`/`lang_to` (renamed from `text`/`from`/`to`).
- The Suggest sheet shows **one row per smia candidate, its full text,
  never split** — `Typ/Kerl [mann]`, `quiet/still/silent` are each one
  row with one Use. Each row shows a PoS badge with the noun gender inside
  it (`subst · m`), and `context` muted beneath. No "best" label.
- **Use** appends the candidate's full text (sense label included) as a
  new translation row.
- **Prefill** appends, per target language, **smia's leading (pos, gender) group** of
  the first answering provider, each as its own translation row, skipping
  any already on the note.
- Removed: `splitAlternatives` for translations, `contextPosTag`,
  `POS_TAG_ALIASES`, `normalizePosTag`, `orderByPos` for translations.

Accepted mockup: `mockups/translations-sheet.html` (implement 1-1; its
note toggle, width toggle and phone frame are mockup chrome only).

## Supersedes

- `note-editor` "Translation candidates are tagged by language and always
  add a row": the `/`-splitting paragraph and the scenarios "A slash
  without spaces is two candidates", "A slash with spaces is two
  candidates" and "No slash-joined text is ever produced" (operator
  decision 2026-12-02 — smia's candidates are units). One box per
  provider, language tags, and "Use always adds a row" stand.
- `note-triage` "Empty fields are prefilled from the operator's primary
  providers": for translations, stabbur no longer orders by PoS itself and
  no longer takes a single value — it takes smia's leading (pos, gender) group.

## Impact

`stabbur/ui/ui.js` only (translations lookup, sheet rows, prefill step).
No schema change: translations stay `[{lang, text}]`.
