# Tasks

Builds on `definitions-split` (unarchived — it adds a provider to that
change's kind and amends none of its requirements). smia only. No stabbur or
hover-translate work is owed: a new provider under an existing kind is
discovered through `GET /providers`.

## 1. The shared ordbokene module (OB9)

- [ ] 1.1 `adapters/_ordbokene.py`: move the article fetch (`/api/articles` → `/{dict}/article/{id}.json`), the `$`-placeholder resolver, `_article_pos`, `_PARADIGM_POS` and `_POS_SWITCH_RE` out of `adapters/ordbokene_examples.py`. Whether gender derivation also lives here is the builder's call (tier 2)
- [ ] 1.2 Concepts table: fetch `/{dict}/concepts.json` once per process, hold it, expose `(id) -> (expansion, class)`. A failed fetch or an unknown id falls back to the id itself and never fails the lookup
- [ ] 1.3 Replace `_ENTITIES` with the concepts lookup in the resolver. `/examples` sense text that read `t_forsk_f`, `e_l`, `f_eks`, `sms_er` now reads the expansion
- [ ] 1.4 `adapters/ordbokene_examples.py` imports from the shared module; its example text, candidate set and ordering are unchanged. Keep/extend its existing tests as the regression proof

## 2. The definitions adapter (OB1, OB2, OB3)

- [ ] 2.1 `adapters/ordbokene_definitions.py`, registered as `registry.register("definitions", "ordbokene", …)`
- [ ] 2.2 Pair guard: `nb→nb` only; anything else raises the same unsupported-pair error `lexin` raises (whether that exception type moves out of `adapters/_lexin.py` into a shared home is the builder's call — it is now used by two adapters)
- [ ] 2.3 Traversal: a definition node with ≥1 explanation of its own is a candidate; a node with none is recursed into. Must cover the wrapper form (`stille` verb), the flat form (`fyr¹`, `stille` noun) and the `sub_definition` form (`stille` adjective) with no per-shape special case
- [ ] 2.4 PoS-switch notes stripped before the "has explanations" test, so `brukt som adverb:` sub-definitions yield nothing
- [ ] 2.5 `definition` = the node's resolved explanations joined `; `, whitespace collapsed. A cross-reference resolves to the **lemma alone** — `hgno` and `definition_order` are never read. An explanation with a placeholder/item count mismatch is dropped; a node left with none yields no candidate
- [ ] 2.6 A cross-reference-only explanation is KEPT (reversing `/examples`' bare-`$` drop for this kind): `fyr²` must yield `ild`, `fyrrom`, `fyringsanlegg`
- [ ] 2.7 `entry` = the article's lemma as written; `pos` = scalar canonical value from the paradigm tags

## 3. Headword matching (OB6, OB7)

- [ ] 3.1 Exact match: `provider_headword` of ordbokene's lemma vs `provider_headword(parse_query(query).base)`, parenthesised groups removed first — the `lexin` LX2/DF7 rule, reused not re-implemented
- [ ] 3.2 Regression test: `fyr` returns no `fyre` candidate, `stille` no `still` candidate, `stilte` returns `candidates: []`
- [ ] 3.3 All homograph articles of the matching lemma contribute; `hgno` appears in no field
- [ ] 3.4 `sub_article` nodes contribute nothing. Regression test: `fyr` returns no `ta fyr`, `gi fyr` or `i fyr og flamme` candidate

## 4. Labels and the article (OB4, OB5)

- [ ] 4.1 Article from the paradigm tags: `Masc`→`en`, `Fem`→`ei`, `Neuter`→`et`; a lemma with both a `Fem` and a `Masc` paradigm → `en/ei`; duplicate paradigms of one gender collapse; non-noun → none
- [ ] 4.2 Entity labels: class `domain` or `rhetoric` → a `[…]` label, as the concepts table's own expansion verbatim. Every other class stays inline in the definition text
- [ ] 4.3 Prefix labels: an explanation's leading `… :` becomes a label, split **after** placeholder resolution (12 of 34 observed prefixes are themselves a placeholder). The PoS-switch note is removed first so it cannot be read as a prefix
- [ ] 4.4 `senses` is at most one member, `[labels] {article}`, labels ` / `-joined and deduplicated; the key is omitted entirely when it would carry neither a label nor an article — never `[]`, never `null`
- [ ] 4.5 `make_definition_blocks_contiguous` on the way out, in ordbokene's own article/definition order within each block. No change to `ordering.py`

## 5. Tests

- [ ] 5.1 Unit tests over recorded article fixtures for `fyr`, `stille`, `bok` and one `i medisin:`-style domain word — not live calls
- [ ] 5.2 The three `stille` verb candidates assert the exact `definition` strings from OB2, in order
- [ ] 5.3 Key-order test: a candidate's keys are `entry`, `definition`, `pos`, `senses`, identical on a cold call and a cached replay
- [ ] 5.4 `/examples` regression: `ordbokene` example text and ordering unchanged by the module move; one test asserts an expanded abbreviation where a raw id was emitted before

## 6. Docs

- [ ] 6.1 `smia/CLAUDE.md`: `ordbokene` under `/definitions`
- [ ] 6.2 `docs/06-smia.md`: the `/definitions` provider list
- [ ] 6.3 `openspec/specs/` sync happens at archive, not here
