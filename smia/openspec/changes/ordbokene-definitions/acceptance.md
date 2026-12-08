# Acceptance — ordbokene-definitions

Verified against the dev stack by calling smia directly — `POST /definitions`
via curl against `smia-backend`, the container rebuilt from this change's
code. A unit test passing on its own is not a pass; every criterion below is a
live HTTP response. "First candidate" means `candidates[0]`.

Every call below uses `lang_from:"nb", lang_to:"nb", provider:"ordbokene"`
unless stated otherwise. Shape criteria are checked on the **raw response
bytes**, once cold and once on the repeat served from the cache — the key
order and the omitted keys must be identical both times.

Upstream is live data: if ordbokene re-edits an article the exact strings
below can move. A criterion that fails **only** because the upstream wording
changed is re-verified against `ord.uib.no` and the new wording recorded here
— it is not a pass by assertion.

## Registration (OB6)

- **OD01** `GET /providers` lists `ordbokene` under `definitions` and still
  under `examples`, with no record count for it under either.
- **OD02** `POST /definitions {query:"fyr", lang_from:"nb", lang_to:"en", provider:"ordbokene"}`
  returns the unsupported-pair error (4xx), and its message names the pair.
- **OD03** There is no `nn` pair anywhere: `{lang_from:"nn", lang_to:"nn"}`
  is rejected too.

## One bruk, one candidate (OB1, OB2)

- **OD04** `{query:"stille"}` returns, among its candidates, three `verb`
  candidates with `entry: "stille"` whose `definition` values are exactly,
  in this order:
  `"stanse, stagge; tilfredsstille"`, `"dempe, lindre"`, `"stemme"`.
- **OD05** No digit and no parenthesis appears in any of those three
  `definition` values.
- **OD06** No candidate in that response has an empty or whitespace-only
  `definition`, and none carries all three senses joined into one string.
- **OD07** `{query:"fyr"}` returns a candidate whose `definition` is
  `"mann, kar"` — the flat article shape, with no wrapper node.
- **OD08** `{query:"stille"}` returns no candidate whose `definition` starts
  with `brukt som` or `brukt`.

## Cross-references (OB2, OB3)

- **OD09** `{query:"fyr"}` returns candidates whose `definition` values
  include `"ild"`, `"fyrrom"` and `"fyringsanlegg"`.
- **OD10** No `definition` anywhere in that response contains a `$`.

## Headword matching (OB6, OB7)

- **OD11** `{query:"fyr"}` returns no candidate whose `entry` is `"fyre"`.
- **OD12** `{query:"stille"}` returns no candidate whose `entry` is `"still"`.
- **OD13** `{query:"stilte"}` returns 200 with
  `{provider:"ordbokene", headword:"stilte", candidates: []}`.
- **OD14** `{query:"fyr"}` returns no candidate whose `entry` is `"ta fyr"`,
  `"gi fyr"` or `"i fyr og flamme"`.
- **OD15** No candidate in any response carries a homograph index — no field
  equals `1`, `2`, `3` as a bare index, and no `entry` carries a superscript
  or a trailing digit.

## The article and labels (OB4, OB5)

- **OD16** `{query:"fyr"}`: the `"mann, kar"` candidate has
  `senses: ["{en}"]`; the lighthouse candidate (`definition` begins
  `"anlegg til å sende ut lys"`) has `senses: ["{et}"]`.
- **OD17** `{query:"bok"}`: the first candidate's `senses` is exactly
  `["{en/ei}"]` — one member, not two.
- **OD18** `{query:"inkontinens"}`: the candidate's `definition` is
  `"svikt i evnen til å holde på urin og avføring"` and its `senses` is
  `["[i medisin] {en}"]` — the domain label is out of the definition text.
- **OD19** `{query:"stille"}`: at least one verb candidate has no `senses`
  key at all (not `[]`, not `null`).
- **OD20** No `definition` or `senses` value in any response above equals or
  contains a raw abbreviation id — specifically none of `t_forsk_f`, `e_l`,
  `f_eks`, `sms_er`, `saerl`, `overf`.

## Ordering, unchanged (OB8)

- **OD21** `{query:"et fyr"}`: the first candidate's `definition` begins
  `"anlegg til å sende ut lys"`.
- **OD22** `{query:"stille", pos:"substantiv"}`: the first candidate has
  `pos: "substantiv"`, and the verb and adjective candidates are all still
  present after it — the count of candidates is identical to the same call
  without `pos`.
- **OD23** In every response above, all candidates sharing a `pos` are
  adjacent.
- **OD24** `{query:"stille"}` then `{query:"stille", pos:"verb"}`: the second
  call issues **no** upstream request to `ord.uib.no` (confirmed in the smia
  container logs), proving ordering runs after the cache read.

## Shape (definitions-split DF3, re-asserted)

- **OD25** Every candidate's keys are drawn from `entry`, `definition`,
  `pos`, `senses` only, in that order, and the top level is `provider`,
  `headword`, `candidates` in that order.
- **OD26** No candidate carries `gender`, `context`, `text`, `sense`,
  `synonyms`, `best` or `pick`.
- **OD27** `POST /definitions {query:"zzzqqq", …}` returns 200 with
  `candidates: []` and `headword: "zzzqqq"`.
- **OD28** `GET` on the `Location` of any of the calls above returns a body
  byte-identical to the POST's.

## The /examples fix, no regression (OB9)

- **OD29** `POST /examples {query:"mann", lang:"nb", provider:"ordbokene"}`
  returns the same example texts, in the same order, as the same call against
  the pre-change container.
- **OD30** An `/examples` response whose `sense` previously contained a raw
  abbreviation id now contains its expansion instead — identify one such word
  during the build and record it here.
- **OD31** With the concepts fetch made to fail (host blocked or the URL
  broken in a scratch container), both `/examples` and `/definitions` still
  return their candidates, with the raw id visible rather than an error.

## Operator checks (live, after the build)

- **OC01** On `/smia/ui/`, the `definitions` kind offers `ordbokene`, and
  `stille` nb→nb shows the three verb senses as separate rows.
- **OC02** Compare that page against `ordbokene.no/bm/søk?q=stille` — the
  senses smia shows match what the page numbers, minus the sub-articles.
