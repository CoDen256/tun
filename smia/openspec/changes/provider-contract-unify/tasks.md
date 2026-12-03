# Tasks — provider-contract-unify

Grows as each type/provider is designed. Acceptance criteria per item are
in `acceptance.md`.

## 1. Cross-type contract

- [ ] 1.1 Shared PoS vocabulary + per-provider mapping helper (design D2);
      `pos` request field accepted on `/translations` (D3), applied after
      the cache read
- [ ] 1.2 Group-contiguous ordering on every `/translations` provider (D4);
      no `best`/`pick` field
- [ ] 1.3 Rewrite `smia/CLAUDE.md` "Part of speech is an ordering signal,
      never a filter" to match D3; update `docs/06-smia.md`'s
      `/translations` shape (pos, gender, sense)

## 2. /translations · dictcc_api

- [ ] 2.1 Exact-match filter on the normalised source side (T1)
- [ ] 2.2 Gender parse from `{…}`; article → gender hint from the query, or the `gender` request field (T2)
- [ ] 2.3 Group by (pos, gender, sense); `Typ/Kerl [mann]` text; register
      list; target notes to `context`; usage ordering (T3–T5)
- [ ] 2.4 Dedupe entries by dict.cc `id` across query variants (T6)
- [ ] 2.5 Tests from the captured raw payloads (`fyr`, `stille`, `bok`,
      `rense`, `lys`) as fixtures

## 3. /translations · dictcc_static

- [ ] 3.1 Extract `dictcc_api`'s term/grouping/ordering logic into one
      shared parser; feed it the static rows (ST1), dump order for usage (ST2)
- [ ] 3.2 Word-class mapping incl. `adj adv` → both, participles → adjektiv (ST3)
- [ ] 3.3 Subject tags into `context` only (ST4); tests for `fyr`, `rett`

## 4. /translations · lexin

- [ ] 4.1 Remove the `nb→en` pair (LX1); update `docs/06-smia.md`
- [ ] 4.2 Exact headword filter; one candidate per definition; pos map incl.
      `verb_no_partisipp`; gender from `mor`; register to context (LX2–LX3)
- [ ] 4.3 Group-contiguous ordering with pos/gender hints (LX4); tests from
      `fixtures/lexin_raw/`
