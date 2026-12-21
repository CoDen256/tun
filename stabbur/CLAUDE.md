# CLAUDE.md

## stabbur — part of the Tun ecosystem

The **learning content** service: captures → triage → reviewed **notes**, plus
the canonical learning audio blobs. A note is authored content; "card" is a
different word for a different entity Mjølnir derives — never use them
interchangeably in this repo.

**Cross-repo design, decisions, pitfalls and the roadmap live in
`docs/` (at the repo root) — start at `README.md`, then `07-decisions.md`.**
Do not re-derive settled decisions.

### Hard boundaries (D43, D44, D45, D74)

- **No Mjølnir concepts here.** No decks, no 6-char card ids, no occurrences,
  no N/E/X/A, no card types. All of that belongs to `mjolnir/hub`, which
  *pulls* from this service. stabbur must not know hub exists.
- **Language-agnostic.** `source_lang` is a real column; `translations` is
  `[{lang, text}]` for any languages, not fixed en/de. `inflections` is a flat
  JSONB, Norwegian-shaped, until a second `source_lang` actually exists.
- **`status` is `draft`/`ready` only.** Never add a "published" state here —
  stabbur never learns whether Mjølnir picked a note up, by design (D74). That
  tracking is entirely `mjolnir/hub`'s own ledger, never pushed back.
- **`audio_blob` is not required for `status=ready`.** "Ready" means reviewed
  and correct, nothing about what a consumer needs. Mjølnir's own eligibility
  filter (audio mandatory, no type-based exception) lives on Mjølnir's side.
- **stabbur owns the canonical learning audio** as `blob/<sha256>`. smia is
  stateless and returns bytes; stabbur stores them.
- Separate database. **No cross-service foreign keys** — service independence
  has to be structural, not nominal.

### The senses model (D172, `stabbur-senses-model`)

- **A word or expression note's meaning is its `senses`** —
  `[{definition: {nb?, en?, de?}, complement?, examples: [{nb, en?, de?}],
  provider?}]`, mirroring smia's `/definitions` sense item (D171) minus
  `labels` (a picking aid in the sheet, never stored). Examples no sense
  owns yet sit in `unsorted_examples`; a promoted capture's context lands
  there. There is no `examples` column any more and no note-level
  complement.
- **`translations` means machine translation of the whole text.** Expression,
  listening, pronunciation and grammar notes use it; **word notes do not** —
  `GET /api/notes` returns `translations: []` for them (the stored value is
  kept, see the next point).
- **`lemma` is now `headword`**, stored as smia writes it (`å` on verbs). Old
  values were renamed, not rewritten — adding `å` is a later normalisation
  package's job. Inflection slots are likewise stored as smia sends them
  (`å kaste`, `har kastet`, `kastet/kasta`).
- **Fields follow the note type** (`db/models.py` `NOTE_TYPE_FIELDS`, mirrored
  by `ui.js` `TYPE_FIELDS`). **A type change hides fields; it never deletes
  them** — every value is still saved and reappears when the type changes
  back. Do not "clean up" hidden values on save.
- The senses migration (`5b8e2c7d1f43`) is **one-way**; its downgrade refuses.

### Depends on

`smia` for enrichment. Nothing else.

## Status

Notes, grammar rules, settings, and blob storage are implemented. `captures`
exists as its own table (`captures-provenance-and-promote`): `POST
/api/captures` ingests a capture and atomically promotes it to a draft note,
making `origin=capture` a reachable, referentially-backed state for the first
time. Relevant docs: `docs/03-data-model.md`, `02-services.md`,
`06-smia.md`, and **D74** for why `item` became `note`.

## IPA: both gestures replace (the old asymmetry is gone)

*(Rewritten by `stabbur-senses-model` SM26. Until then this section was "The
IPA asymmetry between merge and the suggest panel — do not 'fix' it": the
suggest panel's Use APPENDED a candidate, space-separated, because the
operator assembled a phrase's transcription from its tokens, while merge's
"Take IPA" replaced — `stabbur-merge-fixes` D2, `stabbur-triage-queues` D6.)*

smia assembles a phrase's transcription itself now (`ipa-afterfixes`), a
partial one marked with `…`, so there is nothing left for stabbur to
assemble:

- **The IPA sheet's Use REPLACES** the field with that candidate.
- **Merge's "Take IPA" REPLACES**, as before.

There is no "assembled from single words" row and no append path. The sheet
is one box with a collapsible sub-header per dialect in the Settings → IPA
dialect order (only enabled dialects drawn); within a dialect, providers in
their configured order. Rows show the transcription without `/…/`, a PoS
badge (highlighted when it is the note's), and place · provider muted;
partial rows are greyed. Prefill takes the first non-partial candidate
walking that dialect list, then providers — never the render order (SM29).

## Part of speech orders candidates; it never filters them — smia orders

`stabbur-triage-queues` D5, as reworked by `stabbur-senses-model` task 4.6.
The operator's complaint was that dict.cc "picked the wrong PoS", and his
diagnosis was precise: **the right candidate was already in the response and
simply was not first**. So nothing is ever withheld — part of speech decides
the ORDER only.

Since `stabbur-senses-model` that ordering is **smia's**, not stabbur's:

- stabbur sends the note's part of speech as a `pos` hint on
  `/inflections`, `/ipa`, `/tts`, `/definitions` and `/expressions` — never
  on `/translations`, which refuses it, and never on the gate's Stage-1
  lookup, which runs before a part of speech is agreed;
- smia returns candidates already ordered by it, each carrying `pos` as a
  list (`ipa-afterfixes` candidate contract), and stabbur draws them in
  smia's order with a PoS badge, highlighted when it matches the note's;
- the client-side helpers that parsed a leading bracketed `context` tag and
  re-ordered (`contextPosTag`, `POS_TAG_ALIASES`, `normalizePosTag`,
  `orderByPos`), with `splitAlternatives` and `assembleFromTokens`, are
  gone.

Prefill no longer takes "the first candidate of the first provider" for
IPA and audio: it walks the configured dialect list, then providers (SM29).
Do not turn any of this into a filter.

## Senses editor rules (`stabbur-refurbishing-fixes`, 2026-12-21)

*(Until this change a Related-drawer pull became a flat example — a sense
line with only nb pills as `samle seg (samles; møtes)` — and every take was
resolved at commit. Both are gone; do not restore either.)*

- **A take resolves when the gesture starts** (`resolveTake` in `ui/ui.js`):
  opening a destination menu or starting a drag stores the payload; the commit
  applies it and never re-resolves. Candidate ids are positional and every
  provider answer reassigns them. **No bail-out is silent** — every
  `E.sx.undo.pop()` in a gesture path is paired with a toast naming what was
  not applied.
- **A drawer pull carries the drawer sense's pills per language and a
  complement.** Gap → a new sense (complement = the expression's words beyond
  the headword, else the drawer sense's own); existing sense → pill union,
  example appended, complement untouched; Unsorted → the example only (a sense
  line cannot go there). One drawer sense binds to one sense on the note
  (`E.sx.bind`, editor state only): later pulls from it go there, gap drops
  included.
- **An empty sense is removed** — no pill in any language after trimming and
  no examples; complement/provider do not count; an examples-only sense is
  kept (SM10). Live in the editor except the row being worked in
  (`E.sx.edit`, `E.sx.hold`), and silently in `_clean_senses` on every write.
  The save toast does not mention it.
- **The inflection gate has a re-run** in its footer; `prefill()`'s
  `Continue first` refusal stays. **Back to draft** is `/move` with no type
  (D177) — never an un-readying (D176).
- **A replacement draft may be of any type** (D176 amended 2026-12-21): the
  ready note keeps its own type and takes the draft's content. Back to draft
  is in the note and Triage `⋯` menus and leaves you on the ready note.
