> **SUPERSEDED (2026-12-10) by `stabbur-senses-model`** — written against the pre-afterfixes smia contract; do NOT build. Kept for its record; anything still valid is carried over explicitly in `stabbur-senses-model/design.md`.

## Why

stabbur compensates for smia's inflections quirks in `ui.js`:
- `canonicalPos` and `POS_FALLBACK_MAP` translate provider PoS tokens;
- Prefill takes `/inflections`' first candidate even when its PoS doesn't
  match the note (a verb first on a noun note fills nothing);
- the "pos" Prefill step guesses the PoS from the same candidates;
- the query is the note's `lemma`, so the text's own signals (`å`, an article,
  a particle) never reach smia.

smia's `smia-provider-unification` (design IF1–IF9) now reads the text itself,
ranks candidates by PoS, gender and lemma, reports what it detected, and returns
one unified shape with full Norwegian PoS names. This is the stabbur half:
stabbur becomes a pure client of `/inflections`.

## What Changes

- **Request:** `/api/enrich/inflections` (and the Prefill "pos" step) sends
  `{query, lang, pos?}`. `query` is the note's text as written, and `pos` is the
  note's PoS when it has one. stabbur no longer strips `å`, the article or
  parentheses, and no longer queries by `lemma`.
- **Prefill:**
  - The "pos" step reads `detected.pos` from smia's response; there is no
    client-side guessing. `detected` has no `gender` key — the gender is the
    article in `detected.lemma` and in the paradigm.
  - The inflections step takes `candidates[0]` (smia's order) and re-runs
    with the new hint when the PoS changes.
  - `applyParadigm` writes every key the shape has.
- **Verb shape grows** by four fields: `perfektum_partisipp`,
  `perfektum_partisipp_nøytrum`, `perfektum_partisipp_flertall`,
  `presens_partisipp`. Shown in the note editor and triage with the other verb
  fields, and filled by Prefill and by using a candidate.
- **PoS vocabulary** is smia's thirteen values (IF8): `substantiv`, `verb`,
  `adjektiv`, `adverb`, `preposisjon`, `konjunksjon`, `subjunksjon`,
  `pronomen`, `determinativ`, `interjeksjon`, `egennavn`, `tallord`,
  `uttrykk`. All are selectable in the PoS picker; only the four with a shape
  show paradigm fields.
- **dict.cc is no longer an inflections provider.** It disappears from the
  inflections provider list in settings. A stored provider order that still
  names it is read without it.
- **Removed:** `canonicalPos`'s fallback map for inflections and the client-side
  PoS dedup of `/inflections` candidates (`candidatesFrom` "pos"). Slot values
  are stored as smia sends them, `kastet/kasta` included.

## Capabilities

### Modified Capabilities
- `note-editor`: verb fields extended; PoS picker lists the full vocabulary.
- `note-triage`: inflections and PoS prefill follow smia's order and `detected`.
- `smia-enrichment`: the inflections lookup sends the note text and PoS hint.

## Impact

- `stabbur/ui/ui.js`: `SHAPES`, `POS`/`POSAB`, the enrichment request builder,
  `candidatesFrom`, `PREFILL_STEPS` (pos, inflections), `applyParadigm`, and settings
  provider lists. `stabbur/scripts/import/normalize.py`'s `CANONICAL_POS` is widened
  to the same thirteen values.
- `stabbur/routes/enrich.py` stays a pass-through.
- **Data:** no migration. `Note.inflections` is JSONB, so the new keys simply appear.
  Existing `pos` values stay as they are.
- **Mjølnir:** unaffected. `builder/src/projector.js` reads only the four existing
  verb keys, so the new ones are not projected. A later change could use them.
- Depends on `smia/openspec/changes/smia-provider-unification`. Both are built in this
  package.
- **UI:** four more verb inputs in the existing verb field group and a longer PoS list.
  No new screen.
