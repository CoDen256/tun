# Acceptance — definitions-split

Verified against the dev stack by calling smia directly — `POST /definitions`
and `POST /translations` via curl against `smia-backend`, the container
rebuilt from this change's code. A unit test passing on its own is not a pass;
every criterion below is a live HTTP response. "First candidate" means
`candidates[0]`.

Shape criteria are checked on the **raw response bytes**, once on a cold call
and once on the repeat (served from the cache) — the order and the omitted
keys must be identical both times.

These criteria supersede `provider-contract-unify`'s translate-api criteria
wherever they conflict.

## The split (DF1, DF2)

- **DS01** `POST /definitions {query:"en fyr", lang_from:"nb", lang_to:"en", provider:"dictcc_static"}`
  returns 200 with a `Location` header of the form `/definitions/<id>`, and a
  body carrying exactly the top-level keys `provider`, `headword`,
  `candidates`.
- **DS02** `GET` on that `Location` returns the same body.
- **DS03** `POST /definitions {…, provider:"bing"}` returns 400, the message
  names `bing`, and `available` lists exactly
  `["dictcc_api","dictcc_static","google","lexin"]`.
- **DS04** `POST /translations {…, provider:"dictcc_api"}` returns 400 and its
  `available` lists exactly `["bing","deepl","google"]`.
- **DS05** `GET /providers` lists a `definitions` kind with those four
  providers, a `translations` kind with those three, and `google` under both.
- **DS06** `POST /definitions {query:"zzzqqq", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` returns 200 with `candidates: []` and
  `headword: "zzzqqq"` still present.

## headword (DF3)

- **DS07** `{query:"en fyr", …}` → `headword` is `"fyr"`.
  `{query:"å stille opp", …}` → `headword` is `"stille opp"`.
  `{query:"et hus", …}` → `headword` is `"hus"`.

## Candidate shape (DF3)

- **DS08** For every candidate of every `/definitions` provider, the set of
  keys is a subset of `{entry, definition, pos, senses}`. No candidate has a
  `text`, `gender`, `context`, `sense`, `synonyms`, `best` or `pick` key.
- **DS09** Every `pos` present in a `/definitions` response is a JSON string,
  never an array.
- **DS10** No candidate's `definition` contains `[`, `]`, `{` or `}`.
- **DS11** No `senses` key is ever `[]`; a candidate with nothing to say omits
  it. Specifically `{query:"stille", lang_to:"en", provider:"dictcc_static"}`
  → the `adjektiv` candidates have no `senses` key at all.

## The merge (DF4)

- **DS12** `{query:"engelsk", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` → **exactly one** candidate has
  `definition: "English"`, and its `senses` is
  `["[ling.] {en}", "[ubøy. / ling.] {et}"]`.

  *(Corrected while building, 2026-12-08. As written this expected
  `["{en}", "[ubøy.] {et}"]`, which was read off DF4's dump excerpt — and
  that excerpt omits the subject-tag column. Both `engelsk` noun rows carry
  `tags = [ling.]` live, and DF5 and DS15's `[naut.]` both require a subject
  tag to appear inside the bracket. The rule under test — ONE candidate for
  `English`, with one `senses` member per article group — is unchanged.)*
- **DS13** `{query:"ball", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` → **exactly one** candidate has
  `definition: "ball"`, and its `senses` is `["[kule] {en}", "[dans] {et}"]`.
- **DS14** `{query:"rett", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` → the candidates are, in order,
  `{entry:"rett", definition:"right", pos:"adjektiv"}`,
  `{entry:"rett", definition:"straight", pos:"adjektiv"}`,
  `{entry:"rett", definition:"dish", pos:"substantiv", senses:["[gastr.] {en}"]}`.
  No candidate's `definition` is `right/straight`.
- **DS15** `{query:"fyr", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` → two candidates,
  `{entry:"fyr", definition:"guy", pos:"substantiv", senses:["[mann / uform. / coll.] {en}"]}`
  and
  `{entry:"fyr", definition:"lighthouse", pos:"substantiv", senses:["[naut.] {et}"]}`.
- **DS16** `{query:"bok", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` → one candidate, `definition: "book"`,
  `senses: ["{en/ei}"]`.
- **DS17** No `senses` string anywhere in any `/definitions` response contains
  `{m}`, `{f}`, `{n}` or `{m/f}`.

## Exact headword, no superset (DF6)

- **DS18** `{query:"stille", lang_from:"nb", lang_to:"en",
  provider:"dictcc_api"}` → no candidate's `entry` is `stille om`,
  `stille opp`, `stille ut` or any other multi-word phrase; every `entry` is
  `stille` or `å stille`.
- **DS19** `{query:"fyr", lang_from:"nb", lang_to:"en", provider:"dictcc_api"}`
  → no candidate's `definition` is `Fire away!`, `to catch fire` or
  `Have you got a light?`.
- **DS20** `{query:"stille ut", lang_from:"nb", lang_to:"en",
  provider:"dictcc_api"}` → a candidate with `definition: "to feature"` and
  `entry: "å stille ut"` is returned.

  *(Corrected while building, 2026-12-08: this said `entry: "stille ut"`.
  dict.cc writes the infinitive, and DF3 defines `entry` as the provider's
  own term AS WRITTEN — DS18 already allows `å stille` for the same reason.
  The rule under test, that the exact phrase still answers itself, holds.)*

## lexin (DF7)

- **DS21** `{query:"å stille opp", lang_from:"nb", lang_to:"nb",
  provider:"lexin"}` → at least one candidate, and every candidate's `entry`
  begins `stille opp` (the oppslagsord as written, parentheses kept). No
  candidate's `entry` is `stille`.
- **DS22** The same call → no candidate's `entry` is `stille opp noen` or any
  other oppslagsord carrying extra words outside parentheses.
- **DS23** `{query:"fyr", lang_from:"nb", lang_to:"nb", provider:"lexin"}` →
  no candidate is a definition of `brann`, `fyre`, `fyrstikk` or
  `ildsfarlig`; every candidate's `entry` is `fyr`.
- **DS24** `{query:"et fyr", lang_from:"nb", lang_to:"nb", provider:"lexin"}` →
  the first candidate is the lighthouse definition, and its `senses` carries
  `{et}`.
- **DS25** `{query:"fyr", lang_from:"nb", lang_to:"en", provider:"lexin"}` →
  400, the unsupported-pair error.
- **DS26** `POST /inflections {query:"glad (i)", lang:"nb",
  provider:"ordbank"}` still returns `detected.complement: "i"` — the
  query-side parenthesis reading is unchanged by DF7.

  *(Corrected while building, 2026-12-08: `lang` was missing, so the call as
  literally written 400s on `/inflections`' own required-field check.)*

## google on /definitions (DF8)

- **DS27** `{query:"lys", lang_from:"nb", lang_to:"en", provider:"google"}` →
  candidates include
  `{entry:"lys", definition:"light", pos:"adjektiv", senses:["[← lys / lett]"]}`
  and `{entry:"lys", definition:"candle", pos:"substantiv", senses:["[← lys]"]}`.
  No candidate carries a `synonyms` key.
- **DS28** `{query:"rett", lang_from:"nb", lang_to:"en", provider:"google"}` →
  the `pos` values present across candidates include `substantiv`, `adjektiv`
  and `adverb`.
- **DS29** `{query:"fyr", lang_from:"nb", lang_to:"en", provider:"google"}` →
  200 with `candidates: []` and `headword: "fyr"`. Not a 502, not a fallback
  to the machine rendering `dude`.
- **DS30** `{query:"rett", lang_from:"nb", lang_to:"nb", provider:"google"}` →
  exactly two candidates,
  `{entry:"rett", definition:"rettighet", pos:"substantiv"}` and
  `{entry:"rett", definition:"matrett", pos:"substantiv"}`, neither carrying
  `senses`.
- **DS31** `{query:"hus", lang_from:"nb", lang_to:"nb", provider:"google"}` →
  four candidates, one per synset group; the second's `definition` is
  `heimstad / bustad / heim / hytte`.
- **DS32** `{query:"lys", lang_from:"nb", lang_to:"nb", provider:"google"}` →
  the candidate's `definition` is `stearinlys`, not `stearinlys / stearinlys`.
- **DS33** The network is called **once** per `/definitions` google lookup:
  with the cache cold, the smia container log shows a single outbound
  `translate_a/single` request for the call, carrying `dt=bd` and `dt=ss`.

*(DS27–DS33 depend on live Google data. If a probe shows Google's own answer
has changed for one of these words, the criterion is re-measured against the
live response before it is judged failed — the rule under test is the
mapping, not Google's lexicon.)*

## Ordering (DF9)

- **DS34** `{query:"stille", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static", pos:"verb"}` → the first candidate has
  `pos: "verb"`, and the `adjektiv` candidates are all still present.
- **DS35** The same call without `pos` returns the **same set** of candidates
  (same count, same `definition` values) in the provider's own order.
- **DS36** `{query:"å stille", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` with **no** `pos` field → the first candidate has
  `pos: "verb"`.
- **DS37** `{query:"et fyr", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` → the first candidate's `definition` is
  `lighthouse`. With `{query:"en fyr", …}` → the first is `guy`.
- **DS38** `{query:"rett", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` → candidates sharing a `pos` are adjacent, and no
  candidate has a `best` or `pick` key.
- **DS39** Changing only `pos` between two otherwise identical calls makes no
  outbound provider request: with the cache warm for `dictcc_api`, the second
  call's `Location` id is the same and the smia log shows no new dict.cc
  request.

## /translations after the split (DF10)

- **DS40** `POST /translations {query:"jeg er sulten", lang_from:"nb",
  lang_to:"en", provider:"google"}` → body is exactly
  `{"provider":"google","candidates":[{"text":"I am hungry"}]}` — one
  candidate, one key, no `context`.
- **DS41** The same for `provider:"bing"`: one candidate whose only key is
  `text`.
- **DS42** `POST /translations {…, pos:"verb"}` → 400.
- **DS43** A multi-sentence `query` is translated and returned as one
  candidate.

## UI

- **DS44** Opening `/smia/` and choosing `definitions` in the kind selector
  prefills a body with `query`, `lang_from` and `lang_to`; submitting it
  unchanged returns 200 and renders pretty-printed JSON.
- **DS45** With `definitions` selected, the provider picker lists exactly
  `dictcc_api`, `dictcc_static`, `google`, `lexin`. With `translations`
  selected, exactly `bing`, `deepl`, `google`.

## Regression

- **DS46** The full `pytest` suite passes, with no test skipped that was not
  skipped before this change.
- **DS47** `/tts` is unchanged by this work: `POST /tts {query:"stille",
  lang:"nb", provider:"dictcc_api"}` still offers superset transcripts
  (`stille om`, `stille opp`) per `tts-afterfixes` TA7 — DF6's exact-match
  rule did not leak into `/tts`.
- **DS48** `POST /ipa`, `POST /inflections`, `POST /examples` and `POST /links`
  each return their pre-change shape for one spot-check query.
