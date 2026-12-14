# Tasks

## 1. DA1: dict.cc complement senses

- [x] 1.1 In the dict.cc definition builder, admit `<headword> OBJ` and `<headword> P OBJ` terms (P not an adverb-only particle) as items with `complement` = tail; verify with unit tests on `banne` (`over noen/noe`), `stille opp` (`noe`), `stille` (no `opp…` complement, no `noe til rådighet`) for both `dictcc_api` and `dictcc_static` row fixtures
- [x] 1.2 In the dict.cc expression builder, drop terms that 1.1 makes senses of the query; verify by test that `banne` no longer lists `å banne over noen/noe` while `stille` still lists `å stille opp noe`
- [x] 1.3 Extend the merge rule so complements differing only in their final `noe`/`noen` slot merge (complement written `… noe/noen`) and different prepositions never merge; verify with the two new `definitions-api` merge scenarios as unit tests

## 2. DA1: ordbokene "Se:" on /definitions

- [x] 2.1 Drop "Se: …" explanations on the `/definitions` walk too; verify by test that `banne på` yields `{definition:{nb:"være sikker på"}, examples:[…]}` with no `labels`

## 3. DA2: ordbokene "brukt som" and relations

- [x] 3.1 Recognise every `brukt som <pos>` / `brukt <pos>` spelling (colon, `;`, none, abbreviated) as a PoS switch, using the note's own trailing text as the definition when present; verify by tests on `fast`, `god`, `helt`, `rett` (adverb items present, no value or label contains `brukt som adverb`) and `vel` (`brukt som sarkastisk kommentar` kept)
- [x] 3.2 Resolve the `el` relation placeholder to `/` joined without spaces (other relation ids expand through the concepts table); verify by test that `banne i kirken` reads `motsi/spotte en autoritet/noe hellig`

## 4. DA3: dict.cc gloss rule

- [x] 4.1 Remove `uvanlig` from the context words and raise the gloss word limit to 5; verify by tests on `svær` and `et syn` (the two new scenarios) and that `å stille [et spørsmål]` and `[for å bli henrettet]` remain labels

## 5. DA4: dict.cc `<…>` marks

- [x] 5.1 Treat `<…>` as an annotation group in dict.cc term parsing (kept as a label) for `/definitions`, `/expressions` and `/tts` (stripped from `transcript`, in `senses`); verify by tests that `gull` answers definitions with label `Au`, `gull <Au>` is not an expression, and `/tts` `et gull` returns two exact candidates with different `sha256`

## 6. DA5: no gender marks

- [x] 6.1 Strip `{…}` groups nested inside `[…]` brackets before gloss/context classification, and assert no `{` in any dict.cc `/definitions`/`/expressions` value, label, entry or expression; verify with a fixture test on `Typ {m} [ugs.] [Kerl {m}, Bursche {m}]` and a dump-wide test over `dictcc_static` that no output contains `{`

## 7. Cache and verification

- [x] 7.1 Make dict.cc and ordbokene `/definitions` + `/expressions` answers and dict.cc `/tts` answers cached before this change unreachable after deploy (mechanism is the builder's, tier 2); verify a cold and a warm call return the new shape
- [x] 7.2 Run `pytest` in `smia/` green, then check every criterion in `acceptance.md` against the running dev stack — **657 passed, 9 failed; the 9 are pre-existing `/ipa`/NST failures (`test_ipa_adapters`, `test_ipa_route`, `test_nst_length`), identical at HEAD `e16b5ba37` (13 failed there, the other 4 were stale dict.cc expectations updated here). Smia-side criteria 1-6, 8-13, 15-17, 19-21, 23-24 checked against the live providers inside the rebuilt dev container; the stabbur/browser criteria (7, 14, 18, 22) are the tester's. Criterion 11 names `helt`, but the adverb note lives in the `hel` article, which OB6 (exact headword) drops for `helt`: checked on `hel` instead. Criterion 12's `brukt som sarkastisk kommentar` is under the sub-article `vel bekomme`, so it is reached on `/expressions`, not `/definitions`.**

## Workflow follow-up

- Add the cache-invalidation deploy step to the batch's `OPERATOR-CHECKLIST.md`
- Archive with spec sync (`opsx:archive`, "sync now")
