# Tasks

> Extended as each type/provider is locked in during design.

## 1. Cross-type candidate contract

- [x] 1.1 Canonical PoS mapping helper (source tags → the thirteen Norwegian values, else absent) shared by all kinds — `smia/pos.py`
- [x] 1.2 Optional `pos` request field: validated against the thirteen values, rejected otherwise; **not** part of the cache identity (D3 as amended 2026-12-06 — applied after the cache read)
- [x] 1.3 ~~`best: true` marking~~ — dropped (X1 amended to order-only): assert no kind emits `best`
- [x] 1.4 Amend `smia/CLAUDE.md`'s "Part of speech is an ordering signal" section: ordering moves into smia, never-a-filter stays

## 2. /examples shape

- [x] 2.1 Rename candidate `text` → `example` at the response boundary for all five providers; normaliser + dedup on `example`
- [x] 2.2 Pass-through of display-only `translations {en?, de?}`/`pos`/`sense`/`type`/`expression_examples`/`audio` where a provider has them; no field named `translation` (E2 amended)
- [x] 2.3 `type` required on every candidate from the shared vocabulary (expression/example/quotation/sentence); no `best` on `/examples`
- [x] 2.5 `limit` counts non-expression candidates only; expressions returned in full, capped at 10 (design E5)
- [x] 2.4 Invalidate pre-change `/examples` lookup-cache rows (purge or key version); note the one-time step for OPERATOR-CHECKLIST

## 3. /examples — kaikki

- [x] 3.1 Own-list lookup via lemma resolution (Ordbank grouping + kaikki forms)
- [x] 3.2 Full-text index over all kaikki example texts, searched with `_form_expansion`; dedup against own-list
- [x] 3.3 Source repair: swapped fields, inline ` — ` split, citation drop, English heuristic (design K3/K4)
- [x] 3.4 Ranking tiers 1–7 with and without hint (design K2)
- [x] 3.5 Output `{example, translation?, pos?, sense?, type: example|quotation}`

## 3b. /examples — ordbokene

- [x] 3b.1 Article PoS mapping (design O1)
- [x] 3b.2 Sense: join all explanations, resolve `article_ref`/`entity` placeholders, collapse whitespace, drop unresolvable (O2)
- [x] 3b.3 PoS-switch notes (`brukt som …:`) assign `pos` to their examples instead of sense (O3)
- [x] 3b.4 Exact inflected form from `quote.items` for form matching (O4)
- [x] 3b.5 Sub-articles at any depth → one `expression` candidate with `expression_examples` (O5)
- [x] 3b.6 Ordering: expressions first, then tiers 1/2/5/6 (O6)

## 3c. /examples — lexin

- [x] 3c.1 Entry filter: headword (normalised) equals query or query in `mor` forms; drop phrasal verbs/compounds (design L1)
- [x] 3c.2 `kat` → canonical `pos` (L2)
- [x] 3c.3 `eks` → `example` candidates with `def` as sense (L3)
- [x] 3c.4 `idi` → `expression` candidates, final balanced parenthesis as sense (L4)
- [x] 3c.5 Ordering as ordbokene (L5)

## 3d. /examples — tatoeba

- [x] 3d.1 Import nob→eng links, the linked English sentences and the `idiom`/`proverb` tags alongside `nob_sentences` (design T1/T2)
- [x] 3d.2 `translations.en` = all linked English joined `/`; `type` expression/sentence (T1/T2, amended)
- [x] 3d.3 Order: expressions, then exact-form before other-form, then corpus ranking (T5)

## 3e. /examples — leipzig

- [x] 3e.1 Rejection rules for captions, bylines, share text, date stamps, boilerplate (design Z2)
- [x] 3e.2 Exact-form-first ordering for both corpus providers (Z1)
- [x] 3e.3 Import `co_n` from the three archives; collocation filter + top-5 `expression` candidates with `expression_examples` (Z3); record cut-offs as tier-2
- [x] 3e.4 Order expressions, then sentences (Z4)

## 3f. /examples — dictcc_api (design DC1–DC8)

- [x] 3f.1 Register `dictcc_api` for `/examples` (same module as the translations/tts adapters); Ordbank lemma resolution, then DENO + ENNO `dir=2`, keep `sort_num ≥ 20` (DC1)
- [x] 3f.2 Bracket cleaning: labels dropped (list from dict.cc's abbreviations, tier-2), glosses → `sense`, `{…}` dropped (DC4)
- [x] 3f.3 Merge on cleaned phrase; `translations.en`/`.de` joined `/`; `entry_type` → `pos` (DC3, DC5)
- [x] 3f.4 `audio: true` from one batched `ajax_get_audiorecordings` call per pair, `lid81` only; no audio download (DC6)
- [x] 3f.5 Order: hint PoS first, then word count, then dict.cc order (DC7)
- [x] 3f.6 `/tts dictcc_api`: recordings of entries whose phrase equals the requested text come first (DC6 constraint; shared with the TTS walk)
- [x] 3f.7 Update `docs/06-smia.md` (`/examples` provider list) and annotate D70's `/examples` list in `docs/07-decisions.md` (dictcc_api added), never deleting the row

## 4. Verification

- [x] 4.1 Unit tests for repair rules, tiers and hint invariance
- [~] 4.2 Verify acceptance.md C01–C04, E01–E03, K01–K10, O01–O09, L01–L07, T01–T06, Z01–Z06, DC01–DC08, I01, P01–P09, N01–N08, KI01–KI08, W01–W02, D01–D02, P10, R01–R03, P11, IF01–IF16 against the rebuilt dev stack

## 5. /ipa — type-wide contract

- [x] 5.1 Response shape: one flat `candidates` list, each candidate `{ipa, dialect, pos?, notation, place?, partial?, tokens?}`, in the fixed dialect order `standard, east, southwest, west, central, north`, a dialect with no data contributing none; accept an optional `pos` hint, applied AFTER the cache read and NOT part of the cache identity
- [x] 5.2 In-group merge of identical `ipa` (union `pos`) and the five-key ordering; no `best` flag (P2); never filter on PoS
- [x] 5.3 Dialect mapping table (design P1): tags/places → group, `place`, `note`
- [x] 5.4 Phrase assembly per group (design P3): phrase-first, per-word pick, unstressed leading å/en/ei/et, the parentheses rule, partial `…` candidates; remove `mode` / `tokens` / `joined` per-word responses
- [x] 5.5 Notation normaliser shared by all adapters: `'` and `"` tonemes, `ˌ`, no delimiters, no dots
- [x] 5.6 (shared with X3) Update `smia/CLAUDE.md`'s "PoS is an ordering signal" section: smia now orders by the caller's hint; never-a-filter stays
- [x] 5.7 Bump the smia UI's `/ipa` view to render the grouped response

## 6. /ipa — nst

- [x] 6.1 Migration: `nst_lexicon` gains `pos`, `feats`, `source` (`main` / `newwords` / `alt`); `nst_dialect` gains `pos`, `feats`; drop the written register on import
- [x] 6.2 `import_nst`: import the main lexicon, `newwords_2022.csv` (with `alt_transcription_*`) and the `.pron` alternatives; the dialect zip is optional (warn and skip only the dialect half)
- [x] 6.3 Consonant-length derivation on NOFABET (design P5), applied to standard and dialect rows
- [x] 6.4 Agreement test vs kaikki's phonemic forms over shared single-transcription words: exact ≥ 85%, over-marks ≤ 0.1%, and no over-mark after a guarded prefix
- [x] 6.5 The nst adapter emits the grouped shape with PoS
- [x] 6.6 `bin/_check_backup_sources.py` / bootstrap: the dialect zip stays acknowledged as disk-only; the standard half is re-importable from tracked files

## 7. /ipa — operator checklist entries

- [x] 7.1 OPERATOR-CHECKLIST: re-run `import_nst` on the VPS (it reads the existing `nb_uttale_leksika.zip`), then confirm `nst` shows a non-zero record count on `/smia/`

## 8. /ipa — kaikki

- [x] 8.1 Adapter carries the entry PoS (X2 mapping)
- [x] 8.2 Tone conversion: digit → mark at `ˈ`/first syllable; grave/circumflex → mark; strip all tone diacritics (P6.2)
- [x] 8.3 Merge identical normalised phonetic and phonemic strings as phonetic; keep `(ə)`-style optional segments (P6.3, P6.4)
- [x] 8.4 Tags: place → region + `place`; `unstressed` → reduced form for assembly; drop the rest and the notes (P6.5)
- [x] 8.5 Drop character/symbol/letter entries, phoneme/letter-name sounds, and unbalanced strings (P6.6)

## 9. /ipa — wikipron removal

- [x] 9.1 Remove the `wikipron` /ipa adapter, `scripts/import_wikipron.py`, its bootstrap entry, its tests, and the `wikipron_entry` model; add an alembic migration dropping the table (P7)
- [x] 9.2 Remove wikipron from `backup/entrypoint.sh`'s table list and from `docs/06-smia.md`; annotate D70's `/ipa` provider list in `docs/07-decisions.md` (wikipron removed, smia-provider-unification), never deleting the row

## 10. /ipa — ipadict removal

- [x] 10.1 Remove the `ipadict` adapter, `scripts/import_ipadict.py`, its bootstrap entry, its tests (`test_ipa_adapters.py` cases; `test_ipa_multiword.py` fixtures that used it), the `ipa_dict_entry` model, and `providers/open-dict/nb.txt`; add a migration dropping the table. Keep `providers/open-dict/mp3/` (P8)
- [x] 10.2 Remove ipadict from `backup/entrypoint.sh` and `docs/06-smia.md`; annotate D70's `/ipa` list (ipadict removed)

## 11. /ipa — ordbokene removal

- [x] 11.1 Remove ordbokene's `/ipa` registration and its `/ipa` tests; keep the `/examples` adapter; update `docs/06-smia.md` and annotate D70's `/ipa` list (P9)

## 12. /ipa — lexin removal

- [x] 12.1 Remove `adapters/lexin_ipa.py` and its tests; keep lexin's `/translations` and `/examples` adapters; update `docs/06-smia.md` and annotate D70's `/ipa` list (P10). The `/ipa` catalogue is now exactly `kaikki`, `nst`

## 13. /ipa — exposed normaliser (for stabbur's one-time migration)

- [x] 13.1 `POST /ipa/normalize {ipa}` → `{ipa}`, using the same normaliser as the adapters (P4/P6); no provider, no cache

## 14. /inflections — contract (design IF2, IF3, IF8, IF9)

- [x] 14.1 Request `{query, lang, provider, pos?}`; reject `word` and `text`; `pos` validated against the thirteen-value vocabulary (IF8), applied AFTER the cache read and NOT part of the cache identity
- [x] 14.2 Text parsing (`norwegian.py`): strip parentheses, `å`, article → gender class; trailing particle / `seg` → verb + carried particle; multi-word headword first (IF2)
- [x] 14.3 Response `detected:{pos, lemma}` (no `gender` key — a noun's `detected.lemma` carries its article); ladder ranking (IF3), stable inside a rung, never filtering
- [x] 14.4 Amend the candidate-contract vocabulary everywhere it is enforced (`/ipa`, `/examples` pos validation and mapping) to the thirteen values
- [x] 14.5 Invalidate pre-change `/inflections` cache rows (same mechanism as 2.4); note it for OPERATOR-CHECKLIST

## 15. /inflections — shapes and providers (design IF4–IF7)

- [x] 15.1 Candidate identity lemma × PoS × gender class (en+ei merged, et apart); variants joined `/` with the et/en-form first; `lemma` = base form (IF4, IF5)
- [x] 15.2 Verb shape + `perfektum_partisipp`, `_nøytrum`, `_flertall`, `presens_partisipp`; non-core PoS → `{}` (IF6)
- [x] 15.3 ordbank: merge paradigms per 15.1, fill participle slots, IF8 PoS names for non-core groups (IF7)
- [x] 15.4 kaikki: fix presens/participle, flertall, superlativ mapping; `f or m` → `en/ei`; redirect form-of entries; drop prefix/suffix/symbol/character entries; map or drop the tiny leftover classes (IF7, IF8)
- [x] 15.5 Particle carry through every slot when a particle verb is inflected on its head verb
- [x] 15.6 Remove the `dictcc_api` `/inflections` registration, its parser (`_parse_inflection_blocks`, `_split_article`) and its tests; keep the translations/tts adapters; update `docs/06-smia.md` and annotate D70's `/inflections` list in `docs/07-decisions.md` (dict.cc removed), never deleting the row
- [x] 15.7 smia UI's `/inflections` view renders `detected` and the new verb keys — the try-it panel renders the raw JSON for every kind, so `detected` and the participle slots appear as soon as the response carries them; only the prefilled example body needed updating
- [x] 15.8 Unit tests: ladder with/without hint (identical sets), particle carry, kaikki redirect and mapping fixes

