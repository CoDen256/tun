# Tasks — provider-contract-unify

Grows as each type/provider is designed. Acceptance criteria per item are
in `acceptance.md`.

## 1. Cross-type contract

- [x] 1.1 Shared 13-value PoS vocabulary + per-provider mapping helper
      (design D2); `pos` always a list on candidates; `pos` request field
      accepted on **every** kind (D3), applied after the cache read, and
      not part of the cache identity
- [x] 1.2 Group-contiguous ordering on every `/translations` provider (D4);
      no `best`/`pick` field
- [x] 1.3 Rename the request fields across all five kinds: `text`/`word` →
      `query`, `from`/`to` → `lang_from`/`lang_to` (D2c); reject the old
      names rather than aliasing them
- [x] 1.4 Remove the `gender` request field from every kind; read the
      gender hint from the article in `query`, and report a candidate's
      gender as an article (D2b)
- [x] 1.5 Rewrite `smia/CLAUDE.md` "Part of speech is an ordering signal,
      never a filter" to match D3; update `docs/06-smia.md`'s shapes for
      every kind (request vocabulary, pos lists, article gender, flat
      `/ipa` candidates)
- [ ] 1.6 Coordinate with `hover-translate/openspec/changes/smia-request-rename`
      (same batch): the extension's request body must land before the
      rebuilt extension is loaded

## 2. /translations · dictcc_api

- [x] 2.1 Exact-match filter on the normalised source side (T1)
- [x] 2.2 Gender parse from `{…}`; article → gender hint from the query, or the `gender` request field (T2)
- [x] 2.3 Group by (pos, gender, sense); `Typ/Kerl [mann]` text; register
      list; target notes to `context`; usage ordering (T3–T5)
- [x] 2.4 Dedupe entries by dict.cc `id` across query variants (T6)
- [x] 2.5 Tests from the captured raw payloads (`fyr`, `stille`, `bok`,
      `rense`, `lys`) as fixtures

## 3. /translations · dictcc_static

- [x] 3.1 Extract `dictcc_api`'s term/grouping/ordering logic into one
      shared parser; feed it the static rows (ST1), dump order for usage (ST2)
- [x] 3.2 Word-class mapping incl. `adj adv` → both, participles → adjektiv (ST3)
- [x] 3.3 Subject tags into `context` only (ST4); tests for `fyr`, `rett`

## 4. /translations · lexin

- [x] 4.1 Remove the `nb→en` pair (LX1); update `docs/06-smia.md`
- [x] 4.2 Exact headword filter; one candidate per definition; pos map incl.
      `verb_no_partisipp`; gender from `mor`; register to context (LX2–LX3)
- [x] 4.3 Group-contiguous ordering with pos/gender hints (LX4); tests from
      `fixtures/lexin_raw/`

## 5. /translations · google, bing, deepl

- [x] 5.1 One candidate, no `pos`/`gender`/`sense`; `pos`/`gender` accepted
      and inert (MT1–MT2)
- [x] 5.2 `context` = the engine's name (MT3); tests that no other field
      appears and no candidate is dropped on a hint

## 6. /tts · type-wide

- [x] 6.1 `/tts` request accepts `pos` and `gender` (X1); reverse the
      tts-api "no PoS parameter" rule in the spec and in
      `smia/CLAUDE.md`/`docs/06-smia.md`
- [x] 6.2 Base-form reduction shared with `/inflections` (IF2 parsing), no
      lemma resolution (X1); pygmalion's own tiers untouched
- [x] 6.3 `pos`/`gender` as lists on `/tts` candidates, absent when the
      provider's recordings are word-level (X3); ordering is the pick, no
      flag (X2)

## 7. /tts · dictcc_api

- [x] 7.1 Exact-headword filter reusing the `/translations` T1 normaliser
      (DT1)
- [x] 7.2 `rec_id` as the dedupe key across entries and both pairs, plus a
      persisted `rec_id → sha256` memo (DT3) + its migration
- [x] 7.3 Group surviving entries by `rec_id` into one candidate with the
      `pos`/`gender` lists, joined `sense` and verbatim `context` (DT4);
      hint → gender → usage ordering (DT5)
- [x] 7.4 Tests from the captured raw payloads (`rett`, `stille`) proving
      one candidate, three PoS, one fetch

## 8. /tts · kaikki

- [x] 8.1 Dedupe candidates by `mp3_url` across the word's PoS rows before
      fetching (KT1)
- [x] 8.2 No `pos`/`gender` (KT2); `voice` from `tags`, else an `LL-…`
      speaker name, else absent (KT3)
- [x] 8.3 Case-insensitive base-form lookup (KT4); tests for `hus`
      (one candidate, two PoS rows) and `lys` (dialect `voice`)
