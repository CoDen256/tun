# Tasks

## 1. Inflections client

- [ ] 1.1 `/api/enrich/inflections` and the Prefill "pos" lookup send `{query: note.text, lang, pos?: note.pos}`; drop the lemma-based query and the client-side stripping for this kind
- [ ] 1.2 Prefill "pos" step reads `detected.pos`; delete the client-side PoS dedup of inflections candidates and `canonicalPos`'s fallback map
- [ ] 1.3 Inflections Prefill takes `candidates[0]`; re-run on PoS change with the new hint
- [ ] 1.4 `SHAPES.verb` gains the four participle keys (SI4); editor, triage and `applyParadigm` handle them
- [ ] 1.5 `POS` / `POSAB` and `scripts/import/normalize.py` `CANONICAL_POS` widened to the thirteen values (SI5)
- [ ] 1.6 Remove `dictcc_api` from the inflections provider list; a stored order naming it is read without it
- [ ] 1.7 Update `stabbur/CLAUDE.md` where it describes PoS ordering or the inflections query
- [ ] 1.8 Verify acceptance.md SI01–SI08 in the browser against the rebuilt dev stack
