# Tasks

## 1. DA1: dict.cc complement senses

- [ ] 1.1 In the dict.cc definition builder, admit `<headword> OBJ` and `<headword> P OBJ` terms (P not an adverb-only particle) as items with `complement` = tail; verify with unit tests on `banne` (`over noen/noe`), `stille opp` (`noe`), `stille` (no `opp…` complement, no `noe til rådighet`) for both `dictcc_api` and `dictcc_static` row fixtures
- [ ] 1.2 In the dict.cc expression builder, drop terms that 1.1 makes senses of the query; verify by test that `banne` no longer lists `å banne over noen/noe` while `stille` still lists `å stille opp noe`
- [ ] 1.3 Extend the merge rule so complements differing only in their final `noe`/`noen` slot merge (complement written `… noe/noen`) and different prepositions never merge; verify with the two new `definitions-api` merge scenarios as unit tests

## 2. DA1: ordbokene "Se:" on /definitions

- [ ] 2.1 Drop "Se: …" explanations on the `/definitions` walk too; verify by test that `banne på` yields `{definition:{nb:"være sikker på"}, examples:[…]}` with no `labels`

## 3. Cache and verification

- [ ] 3.1 Make dict.cc and ordbokene `/definitions` + `/expressions` answers cached before this change unreachable after deploy (mechanism is the builder's, tier 2); verify a cold and a warm call return the new shape
- [ ] 3.2 Run `pytest` in `smia/` green, then check every DA1 criterion in `acceptance.md` against the running dev stack

## Workflow follow-up

- Add the cache-invalidation deploy step to the batch's `OPERATOR-CHECKLIST.md`
- Archive with spec sync (`opsx:archive`, "sync now")
