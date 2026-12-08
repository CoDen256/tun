# Tasks

Builds after `smia-provider-unification` + `provider-contract-unify` (it
amends both). smia only — the stabbur and hover-translate amendments are owed
and recorded in the batch's `OPERATOR-CHECKLIST.md`, not done here.

## 1. The new kind (DF1, DF2)

- [ ] 1.1 `registry.py`: add `definitions` to `KINDS`
- [ ] 1.2 `app.py`: `_extract_definitions_input` (`query`, `lang_from`, `lang_to`) and `register_lookup_routes(app, "definitions", …, read_text_pos=True)` — the text's own PoS signal is read, as `/tts` does
- [ ] 1.3 Top-level `headword` on every `/definitions` response, including an empty one, and on `GET /definitions/{id}`. It is derived at the response boundary, not stored in the cached payload
- [ ] 1.4 `/translations`: reject a `pos` field with a 400; stop passing the hint to the orderer for this kind

## 2. The shared dict.cc builder (DF3, DF4, DF5, DF6)

- [ ] 2.1 `adapters/_dictcc_terms.py`: merge key `(pos, definition)`; one candidate per target word, no `/`-joining of words
- [ ] 2.2 `senses` built per candidate: one member per distinct article group among the contributing entries, first-appearance order, `[labels] {article}` notation, ` / ` separator, deduplicated; omitted entirely when empty
- [ ] 2.3 Register abbreviations and subject tags go **inside** the bracket (source-side labels first), not into a dropped `context`. Extend `REGISTER_LABELS` from observed payloads — a misclassification costs a label's position, never a candidate (tier 2)
- [ ] 2.4 Field rename `text` → `definition`; add `entry` (the source term with `{…}`/`[…]` removed); `pos` scalar; drop `gender`, `context`, `sense`
- [ ] 2.5 Keep the exact-headword filter unchanged — do **not** adopt `/tts` TA7's containment (DF6). Add a regression test that `stille` returns no `stille om`/`stille opp` entry

## 3. Providers move kind (DF7, DF8, DF10)

- [ ] 3.1 `dictcc_api`, `dictcc_static`: register under `definitions`, unregister from `translations`
- [ ] 3.2 `lexin_translate`: register under `definitions`; strip parenthesised groups from LEXIN's oppslagsord before the headword compare; `entry` keeps the parentheses; article + register note move into `senses`
- [ ] 3.3 `google`: register under **both** kinds. `/translations` reads `sentences[].trans` as today; `/definitions` adds `dt=bd`/`dt=ss` to the same call, `hl` = source language. Whether this is one module or two is the builder's call (tier 2)
- [ ] 3.4 `google` `/definitions` cross-language pair: one candidate per `dict[].entry[]` word; `pos` straight off the group (no mapping table); `entry` = `base_form`; `senses` = `["[← a / b]"]` from `reverse_translation`; ordered by `score` desc; zero candidates when `dict[]` is absent
- [ ] 3.5 `google` `/definitions` `nb→nb`: one candidate per `synsets[].entry` group, synonyms deduplicated and ` / `-joined into `definition`, no `senses`. No synonyms on any other pair, and no `synonyms` field anywhere
- [ ] 3.6 `google`/`bing`/`deepl` `/translations`: candidate is `{text}` only — drop the engine-name `context`

## 4. Ordering (DF9)

- [ ] 4.1 `ordering.py`: a `/definitions` order — `pos` hint (explicit or read off the query's text), then a `senses` member whose `{article}` matches the query's article, then the provider's own ranking. Applied after the cache read
- [ ] 4.2 Contiguous **`pos`** blocks only; remove any gender-based grouping for this kind. No `best`/`pick` field

## 5. UI

- [ ] 5.1 `ui/ui.js`: `definitions` in `EXAMPLE_BODIES` and the kind selector; provider picker reads the catalog per kind so `translations` stops offering dictcc/lexin

## 6. Cache, docs, tests

- [ ] 6.1 Retire the now-unreachable `translations` cache rows for `dictcc_api`, `dictcc_static` and `lexin` — purge or key version, builder's call (tier 2, as IF9/AF9/PA11); one line for `OPERATOR-CHECKLIST.md`
- [ ] 6.2 Move and rewrite the dict.cc/lexin tests from `tests/test_translate_adapters.py` to a `/definitions` test module; add fixtures for the merge cases (`engelsk`, `ball`), the google `dict[]`/`synsets` shapes, and the lexin parenthesis match
- [ ] 6.3 `smia/CLAUDE.md`: add `/definitions` to the endpoint list; note the `/definitions` scalar-`pos` and no-`gender` exceptions beside the `/inflections` and `/tts` ones; note that DF6 does **not** adopt `/tts`'s containment
- [ ] 6.4 `docs/06-smia.md`: split the `/translations` row into two and correct the `pos` ownership claim withdrawn in DF8
- [ ] 6.5 `adapters/google_translate.py`: delete the docstring paragraph asserting that `dict[]`'s `pos` describes the target word, and record the live finding in its place
- [ ] 6.6 Full `pytest` run green
