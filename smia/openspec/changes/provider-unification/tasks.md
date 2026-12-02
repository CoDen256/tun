## 1. /ipa type-wide contract

- [ ] 1.1 Response shape: six fixed groups (`standard, east, southwest, west, central, north`) and the candidate shape `{ipa, pos, notation, place?, note?, partial?, tokens?}`; accept an optional `pos` hint (cache key includes it)
- [ ] 1.2 In-group merge of identical `ipa` (union `pos`) and the five-key ordering; no `best` flag; never filter on PoS
- [ ] 1.3 Dialect mapping table (design D1): tags/places → group, `place`, `note`
- [ ] 1.4 Phrase assembly per group (design D3): phrase-first, per-word pick, unstressed leading å/en/ei/et, the parentheses rule, partial `…` candidates; remove `mode` / `tokens` / `joined` per-word responses
- [ ] 1.5 Notation normaliser shared by all adapters: `'` and `"` tonemes, `ˌ`, no delimiters, no dots
- [ ] 1.6 Update `smia/CLAUDE.md`'s "PoS is an ordering signal" section: smia now orders by the caller's hint; never-a-filter stays
- [ ] 1.7 Bump the smia UI's `/ipa` view to render the grouped response

## 2. nst provider

- [ ] 2.1 Migration: `nst_lexicon` gains `pos`, `feats`, `source` (`main` / `newwords` / `alt`); `nst_dialect` gains `pos`, `feats`; drop the written register on import
- [ ] 2.2 `import_nst`: import the main lexicon, `newwords_2022.csv` (with `alt_transcription_*`) and the `.pron` alternatives; the dialect zip is optional (warn and skip only the dialect half)
- [ ] 2.3 Consonant-length derivation on NOFABET (design D5), applied to standard and dialect rows
- [ ] 2.4 Agreement test vs kaikki's phonemic forms over shared single-transcription words: exact ≥ 85%, over-marks ≤ 0.1%, and no over-mark after a guarded prefix
- [ ] 2.5 The nst adapter emits the grouped shape with PoS
- [ ] 2.6 `bin/_check_backup_sources.py` / bootstrap: the dialect zip stays acknowledged as disk-only; the standard half is re-importable from tracked files

## 3. Operator checklist entries

- [ ] 3.1 OPERATOR-CHECKLIST: re-run `import_nst` on the VPS (it reads the existing `nb_uttale_leksika.zip`), then confirm `nst` shows a non-zero record count on `/smia/`
