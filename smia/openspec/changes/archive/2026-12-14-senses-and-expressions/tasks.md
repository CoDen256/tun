# Tasks — senses-and-expressions

Builds after `smia-provider-unification`, `provider-contract-unify`,
`definitions-split` and `ordbokene-definitions`; it amends all of them, so it
must also archive after them. smia only. The stabbur, hover-translate and
Mjølnir amendments are owed and recorded in the batch's
`OPERATOR-CHECKLIST.md`.

*Groups 8+ are added as the design walk settles tatoeba, leipzig,
dict.cc and the try-it `pos` dropdown.*

## 1. Remove /examples (SE1)

- [x] 1.1 Remove `examples` from `registry.py` kinds and its routes from `app.py` (`POST /examples`, `GET /examples/{id}`)
- [x] 1.2 Delete every adapter registered only under `examples`, plus `adapters/_examples.py` and `example_text.py`. (tatoeba and leipzig go entirely, group 8)
- [x] 1.3 Delete the examples-only tests. Port any helper test that another kind still uses
- [x] 1.4 Retire `/examples` cache rows. Purge or key-version is the builder's call (tier 2)

## 2. The shared shape (SE2, SE3, SE6)

- [x] 2.1 `/definitions` candidate `{entry, pos, gender, definitions:[item]}`, item `{definition, complement, labels, examples}`; group by `(entry, pos, gender)`; key order re-imposed on cold, cached and GET paths; no empty containers or nulls
- [x] 2.2 `_dictcc_terms.py`: `[…] {article}` → candidate `gender` + item `labels`; items keyed by target word inside the `(entry, pos, gender)` candidate
- [x] 2.3 Port `dictcc_api`, `dictcc_static` and `google` to the shape; their content changes are group 10
- [x] 2.4 Text verbatim from the source: no capitalisation or final dot added; whitespace collapsed
- [x] 2.5 `limit` (optional, positive int) on `/definitions`, applied after ordering, outside the cache identity
- [x] 2.6 Retire pre-change `/definitions` cache rows (tier 2, as 1.4)

## 3. /expressions kind (SE4, SE5)

- [x] 3.1 `registry.py` + `app.py`: `expressions` kind, `POST`/`GET`, `{query, lang?, provider, pos?, limit?}`. `lang` ≠ `nb` → 400. Top-level `headword`. Key order re-imposed
- [x] 3.2 Ordering: PoS tier (hint match → no pos → other pos; inactive without a hint), then gender, then richness (examples → definitions only → bare), then fewer extra words, then source order. Never filters. `limit` after ordering, outside the cache identity
- [x] 3.3 `GET /providers` lists `expressions` and no `examples`

## 4. ordbokene /definitions (SE7)

- [x] 4.1 Item per definition node with its own explanation; `examples` = direct `example` nodes, `$`-resolved, mismatches skipped (reuse the old `/examples` resolution)
- [x] 4.2 A PoS-switch sub-node → an item (enclosing definition + its examples) in the candidate of the named PoS
- [x] 4.3 Merge homograph articles with the same lemma, PoS and gender into one candidate, article order kept
- [x] 4.4 Candidate `gender` from paradigm tags; item `labels` from the colon prefix, as plain strings

## 5. ordbokene /expressions (SE8)

- [x] 5.1 `sub_article` nodes of the exact-lemma articles only, with no extra requests; one candidate per sub-article; no `pos`
- [x] 5.2 Items per definition node; "Se: …"-only explanations dropped; items with neither field dropped; `[a|b]` → `a/b`
- [x] 5.3 Register `ordbokene` under `expressions`

## 6. lexin (SE9, SE10)

- [x] 6.1 `/definitions`: item per entry (`def` → `definition.nb`, `eks` → `examples`); group by `(entry, pos, gender)`; oppslagsord parenthesis → `complement`, removed from `entry`
- [x] 6.2 `/definitions` labels: `kom` (minus `pol-N`/`hom-N`), a leading `(… :)` usage note lifted out of the definition, and `grm`. Never split on "brukes også som …"
- [x] 6.3 `_lexin.py`: parse `grm` and `sms` (today ignored)
- [x] 6.4 `/expressions`: related entries (whole-word containment or a `~`-part equal to the headword; own `pos`; grouped by `(expression, pos)`; complement), idioms (L4 split; no `pos`; no group → bare), compounds (`~` and inflection tail removed; deduplicated; bare)
- [x] 6.5 Register `lexin` under `expressions`

## 7. kaikki (SE11, SE12)

- [x] 7.1 Importer: store every sense (gloss, tags, gender, examples of type `example` with their translation), plus each entry's `derived` list. The storage shape and migration are the builder's call (tier 2)
- [x] 7.2 `/definitions` `nb→en` only: exact word; items per sense; `form-of`/`alt-of` dropped; labels filtered (gender tags → `gender`, inflection-only tags dropped); merge by word/PoS/gender in dump order
- [x] 7.3 `/expressions`: `derived` of the exact entries; fill those that are entries; bare otherwise; no containment search
- [x] 7.4 Register `kaikki` under `definitions` and `expressions`; remove `kaikki_examples` and its full-text index use

## 8. tatoeba and leipzig removed (SE13)

- [x] 8.1 Delete `adapters/tatoeba.py`, `adapters/leipzig.py`, `adapters/_ranking.py`, and `adapters/_form_expansion.py` if no remaining importer uses it
- [x] 8.2 Delete `scripts/import_tatoeba.py`, `fetch_tatoeba_extras.py`, `import_leipzig.py`, `import_leipzig_collocations.py`, `_corpus_import.py` and their `bootstrap.py` steps; delete `providers/tatoeba/`
- [x] 8.3 Alembic migration dropping `corpus_sentence` and `corpus_collocation` (and their models). This is operator-approved removal (SE13), not a tier-3 stop
- [x] 8.4 Record in the batch OPERATOR-CHECKLIST: the stale corpus-table comments in `backup/entrypoint.sh` are owed

## 10. lang, dict.cc, google (SE14, SE15, SE16)

- [x] 10.1 `/definitions` and `/expressions` take `lang` (default `nb`); `lang_from`/`lang_to` → 400 naming the retired field; every provider accepts `nb` only and fills every target it holds
- [x] 10.2 dict.cc `/definitions`: read both NO-EN and NO-DE on `nb`; one `{en, de}` item when a candidate has exactly one word per language, otherwise one item per target word per language (amended 2026-12-09); items grouped by `(entry, pos, gender)`
- [x] 10.3 dict.cc `/expressions` (`dictcc_api` and `dictcc_static`): multi-word terms containing the headword as whole words after annotation removal; expression as written; one item merging en+de (`/`-joined targets) and deduplicated labels; `pos` from the word class; `audio: true` from the API's recordings call only. Remove `DictccApiExamplesAdapter`
- [x] 10.4 google `/definitions`: two requests (`en`, `de`; synsets read from both); items per dictionary word (`←` label) and per deduplicated synonym group (`synonym` label); grouped by `(entry, pos)`; `pos` canonicalised (unknown → none); sections in `nb`, `en`, `de` order

## 9. UI and docs

- [x] 9.1 Try-it console: drop `examples`; add `expressions` with a prefilled `{query, provider}` body and its own provider list
- [x] 9.4 Try-it PoS hint select, two-way synced with the JSON body, per-kind prefill, disabled for translations, hidden for links/stt. Implement `mockups/smia-tryit-pos.html` 1-1 (minus the MOCKUP tag and fake Send). Update `EXAMPLE_BODIES` to the new bodies (`lang`, no `lang_from`/`lang_to` on definitions; expressions added; examples removed)
- [x] 9.2 `docs/06-smia.md` and `smia/CLAUDE.md`: kinds list (no `/examples`, add `/expressions`); the `/definitions` shape (gender on the candidate, labels/complement/examples on the item; amend the DF3 paragraph and the "every other kind keeps the lists" notes)
- [x] 9.3 ADR row in `docs/07-decisions.md`: `/examples` removed; a `/definitions` candidate is an entry/PoS/gender holding sense items; `/expressions` is a kind (cross-cutting: it changes what stabbur stores)

## 11. dict.cc glosses and value merging (operator, 2026-12-09)

- [x] 11.1 Classify dict.cc sense brackets as gloss or context (`is_gloss`); glosses become definition values (`nb` on the Norwegian side, the pair's language on the target side, comma-split), context stays in `labels`; on `/definitions` and `/expressions`
- [x] 11.2 `senses.merge_items`: items of one candidate sharing a value in one language (casefolded, same complement) merge transitively; values `/`-joined; labels and examples unioned. Applied by dict.cc and by `Groups` (ordbokene, lexin, kaikki); google's items cannot share a value
- [x] 11.3 dict.cc `/expressions`: unglossed entries keep the one shared item; a Norwegian-glossed entry is its own item, merged back if it shares a value
- [x] 11.4 Cache key versions bumped: `/definitions` v4, `/expressions` v2
