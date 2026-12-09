# Acceptance — senses-and-expressions

Verified against the dev stack by calling smia directly with curl against
`smia-backend`, rebuilt from this change's code. A unit test passing on its
own is not a pass: every criterion below is a live HTTP response. Shape
criteria are checked on the raw response bytes, once cold and once on the
cached repeat, and both must be identical. ordbokene criteria depend on
ord.uib.no's live content as of 2026-12-09. If upstream has changed, record
the observed values rather than failing silently.

These criteria supersede `definitions-split`'s DS criteria and
`ordbokene-definitions`' criteria wherever they conflict.

## /examples is gone (SE1)

- **SX01** `POST /examples {query:"stille", provider:"ordbokene"}` returns
  404. `GET /providers` has no `examples` key.
- **SX02** `GET /providers` has an `expressions` key listing `ordbokene`,
  and `ordbokene` is also listed under `definitions`.

## /definitions sense shape (SE2, SE3)

- **SX03** For every candidate of `POST /definitions` with `ordbokene`
  (`stille`, nb→nb), `dictcc_static` (`fyr`, nb→en), `lexin` (`stille`,
  nb→nb) and `google` (`fyr`, nb→en), the keys are a subset of
  `entry, pos, gender, labels, definitions, examples`, in that order. No
  candidate has `definition`, `senses`, `context` or `sense`. `pos` and
  `gender`, when present, are strings.
- **SX04** `dictcc_static` `fyr` (nb→en): one candidate is exactly
  `{"entry":"fyr","pos":"substantiv","gender":"en","labels":["mann","uform.","coll."],"definitions":{"en":"guy"}}`.
  No `labels` member anywhere contains `[`, `]`, `{` or `}`.
- **SX05** `dictcc_static` `engelsk` (nb→en): two candidates with
  `definitions: {en: "English"}`, one with `gender: "en"` and one with
  `gender: "et"` and `labels: ["ubøy."]`.
- **SX06** No candidate on any of the SX03 calls has `examples: []`,
  `labels: []`, `definitions: {}` or a `null` value.

## ordbokene on /definitions (SE6)

- **SX07** `ordbokene` `stille` (nb→nb): a `verb` candidate has
  `definitions: {"nb": "legge fram"}` and `examples` equal to
  `[{"nb":"stille et spørsmål"},{"nb":"stille betingelser"},{"nb":"legen har stilt en diagnose"}]`.
- **SX08** Same call: an `adjektiv` and an `adverb` candidate both have
  `definitions.nb` `uten bråk og uro; lydløs`. The adverb one's `examples`
  contains `{"nb":"snøen falt tett og stille"}` and directly follows the
  adjective one. No value anywhere in the response contains `brukt som`.
- **SX09** Same call: a `substantiv` candidate is
  `{"entry":"stille","pos":"substantiv","gender":"et","labels":["i norsk folkemusikk"],"definitions":{"nb":"måte å stemme en fele på"},"examples":[{"nb":"slåtten går på et spesielt stille"}]}`.
- **SX10** `ordbokene` `ta` (nb→nb): the first candidate's `examples`
  begins with `{"nb":"ta tauet"}`. It is lowercase with no final dot, not
  `Ta tauet.`. At least one candidate has `definitions` but no `examples`.
- **SX11** `ordbokene` `fyr` (nb→nb): no candidate's `entry` is `ta fyr`,
  `gi fyr` or `i fyr og flamme`. `et fyr` puts a `gender: "et"` candidate
  first.

## /expressions (SE4, SE5, SE7)

- **SX12** `POST /expressions {query:"ta", provider:"ordbokene"}` → 200,
  top-level keys `provider, headword, candidates` in that order,
  `headword: "ta"`. `GET` on `Location` returns identical bytes.
- **SX13** Same call:
  - more than 10 candidates
  - candidates include `ta av`, `ta for seg`, `ta seg inn`, `ta over`
  - every `pos` is `verb`
  - candidate keys are a subset of `expression, pos, meanings`, in order
  - no candidate has `type`, `sense` or `expression_examples`
- **SX14** Same call: exactly one `ta seg inn` candidate, whose `meanings`
  equals
  `[{"definitions":{"nb":"komme seg inn"},"examples":[{"nb":"de tok seg inn gjennom vinduet"}]},{"definitions":{"nb":"få igjen krefter; samle seg"},"examples":[{"nb":"ta seg inn etter VM"}]}]`.
- **SX15** Same call: the `ta av` candidate has ≥ 6 meanings, one of them
  `{"definitions":{"nb":"gi ly"},"examples":[{"nb":"skogen tar av for vinden"}]}`.
  `ta av` precedes `ta seg inn`.
- **SX16** `/expressions` `stille`:
  - `den stille uke` has a meaning whose `definitions.nb` starts
    `uka fra palmesøndag til påskeaften` and that has no `examples` key
  - exactly one candidate is `stille klokka etter noe/noen`
  - no `expression` contains `[` or `|`
  - no `definitions.nb` starts with `Se:`
  - `stille sitt lys under en skjeppe` is absent
- **SX17** `/expressions` `stille` with `pos: "adjektiv"`: every
  `adjektiv` candidate precedes every `verb` candidate, and the set of
  `expression` values equals that of the call without `pos`.
- **SX18** `/expressions {query:"zzzqqq", provider:"ordbokene"}` →
  200 with `{"provider":"ordbokene","headword":"zzzqqq","candidates":[]}`.
  `provider:"bing"` → 400 naming `bing`. `lang:"en"` → 400.

## Try-it console (smia-ui)

- **SX19** On `/smia/` (claude-in-chrome), the kind selector lists
  `expressions` and `definitions` and does not list `examples`. Selecting
  `expressions` prefills a body that returns 200 when sent unchanged, and the
  provider picker offers `ordbokene`.
