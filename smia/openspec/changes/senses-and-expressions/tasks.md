# Tasks — senses-and-expressions

Builds after `smia-provider-unification`, `provider-contract-unify`,
`definitions-split` and `ordbokene-definitions`; it amends all of them, so it
must also archive after them. smia only. The stabbur, hover-translate and
Mjølnir amendments are owed and recorded in the batch's
`OPERATOR-CHECKLIST.md`.

*Groups 5+ are added as the design walk settles lexin, kaikki, tatoeba,
leipzig, dict.cc and the try-it `pos` dropdown.*

## 1. Remove /examples (SE1)

- [ ] 1.1 Remove `examples` from `registry.py` kinds and its routes from `app.py` (`POST /examples`, `GET /examples/{id}`). Unknown-kind requests get the standard 404
- [ ] 1.2 Delete every adapter registered only under `examples`, plus `adapters/_examples.py` and `example_text.py`. Keep the `tatoeba` and `leipzig` tables and imports until their design step decides (pending)
- [ ] 1.3 Delete the examples-only tests. Port any helper test that another kind still uses
- [ ] 1.4 Retire `/examples` cache rows. Purge or key-version is the builder's call (tier 2)

## 2. /definitions candidate = one sense (SE2, SE3)

- [ ] 2.1 New candidate shape `{entry, pos, gender, labels, definitions, examples}`, key order re-imposed on cold, cached and GET paths
- [ ] 2.2 `_dictcc_terms.py`: split the `[…] {article}` member into `gender` (scalar) + `labels` (plain list). The merge key becomes `(pos, gender, target word)`
- [ ] 2.3 Port every other `/definitions` adapter (`dictcc_api`, `dictcc_static`, `lexin`, `google`) to `definitions: {<lang_to>: …}` + `gender` + `labels`, keeping their current content. Their content changes come in groups 5+
- [ ] 2.4 Text verbatim from the source: no capitalisation or final dot added; whitespace collapsed
- [ ] 2.5 Retire pre-change `/definitions` cache rows (tier 2, as 1.4)

## 3. /expressions kind (SE4, SE5)

- [ ] 3.1 `registry.py` + `app.py`: `expressions` kind, `POST`/`GET`, `{query, lang?, provider, pos?}`. `lang` ≠ `nb` → 400. Top-level `headword` as `/definitions`. Key order re-imposed
- [ ] 3.2 Shared ordering for this kind: pos hint, then gender from the query article, then fewer extra words, then source order. Never filters
- [ ] 3.3 `GET /providers` lists `expressions` and no `examples`

## 4. ordbokene (SE6, SE7)

- [ ] 4.1 `/definitions`: attach each definition node's direct `example` nodes as `examples: [{nb}]`, `$`-resolved, mismatches skipped (reuse the old `/examples` resolution)
- [ ] 4.2 `/definitions`: a PoS-switch sub-node (`brukt som adverb:` …) yields its own candidate with that `pos`, the enclosing `definitions`, and its own examples, directly after the enclosing candidate
- [ ] 4.3 `/definitions`: emit `gender` from paradigm tags and `labels` from the colon prefix, as plain fields
- [ ] 4.4 `/expressions`: walk `sub_article` nodes of the exact-lemma articles only, with no extra requests. One candidate per sub-article; `meanings` per definition node with its own explanation; "Se: …"-only explanations dropped; meanings with neither definition nor examples dropped
- [ ] 4.5 `/expressions`: `[a|b]` slots → `a/b`; `pos` from the containing article
- [ ] 4.6 Register `ordbokene` under `expressions`

## 9. UI and docs

- [ ] 9.1 Try-it console: drop `examples`; add `expressions` with a prefilled `{query, provider}` body and its own provider list
- [ ] 9.2 `docs/06-smia.md` and `smia/CLAUDE.md`: kinds list (no `/examples`, add `/expressions`), and the `/definitions` sense shape (`gender`/`labels` fields replace the `senses` notation; amend the DF3 paragraph)
- [ ] 9.3 ADR row in `docs/07-decisions.md`: `/examples` removed, a `/definitions` candidate is a sense, `/expressions` is a kind (cross-cutting: it changes what stabbur stores)
