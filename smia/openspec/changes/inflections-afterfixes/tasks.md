# Tasks

Builds after `smia-provider-unification` + `provider-contract-unify`; before
stabbur's `stabbur-inflections`.

## 1. Query reading (AF5, norwegian-input)

- [ ] 1.1 `parse_query`: parenthesised part → `complement` (not discarded); everything after the first word outside parentheses → `particle` (multi-word, `seg ned`); a particle signals `verb` with or without `å`; accept `en/ei` as a leading article; article echoed as typed. Stop using `TRAILING_PARTICLES` in the parser (the match-key helpers keep it)
- [ ] 1.2 Check every kind's use of `parse_query` (`/translations`, `/ipa`, `/tts`, `/examples`) still passes its tests with the new reading; fix any that relied on the parenthesis being dropped silently

## 2. /inflections response (AF2–AF5)

- [ ] 2.1 Candidate `lemma` → `headword`; verb headword `å …` incl. particle
- [ ] 2.2 Candidate `pos` scalar; no `gender` key on candidates
- [ ] 2.3 `detected = {pos?, lemma, article?, particle?, complement?}` from the text only; `order_inflections_payload` stops writing the hint or the first candidate into `detected` (the hint still orders)

## 3. Paradigm content (AF1, AF6, AF7)

- [ ] 3.1 `infinitiv` prefixed `å `, `perfektum` prefixed `har ` (once, before the joined variants: `har kastet/kasta`), both providers
- [ ] 3.2 Carried particle → only `infinitiv`/`presens`/`preteritum`/`perfektum`; the four participle slots absent; a provider multi-word headword keeps its own forms
- [ ] 3.3 Verb slot order: `presens_partisipp` before `perfektum_partisipp`
- [ ] 3.4 Re-emit the paradigm in canonical slot order after the cache read; turn off Flask's JSON key sorting for responses (check no other kind's test depends on sorted output)

## 4. Collapse (AF8)

- [ ] 4.1 Collapse candidates with identical `headword` + `pos` + `paradigm`, keeping the first position — both providers

## 5. Cache, docs

- [ ] 5.1 Invalidate pre-change `/inflections` cache rows (AF9; same mechanism as IF9); one line for OPERATOR-CHECKLIST
- [ ] 5.2 `smia/CLAUDE.md` (gender-list sentence gets the /inflections exception) and `docs/06-smia.md`'s `/inflections` shape
- [ ] 5.3 Amend the smia UI's inflections rendering if it reads `lemma`/`pos[]`/`gender`

## 6. Verify

- [ ] 6.1 Every criterion in `acceptance.md` against the dev stack (curl to `smia-backend`)
