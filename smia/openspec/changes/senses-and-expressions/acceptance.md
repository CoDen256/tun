# Acceptance — senses-and-expressions

Verified against the dev stack by calling smia directly with curl against
`smia-backend`, rebuilt from this change's code. A unit test passing on its
own is not a pass: every criterion below is a live HTTP response. Shape
criteria are checked on the raw response bytes, once cold and once on the
cached repeat, and both must be identical. ordbokene and LEXIN criteria
depend on upstream content as of 2026-12-09. If upstream has changed, record
the observed values rather than failing silently.

These criteria supersede `definitions-split`'s DS criteria and
`ordbokene-definitions`' criteria wherever they conflict.

## /examples is gone (SE1)

- **SX01** `POST /examples {query:"stille", provider:"ordbokene"}` returns
  404. `GET /providers` has no `examples` key.
- **SX02** `GET /providers` has an `expressions` key listing `ordbokene`,
  `lexin`, `kaikki`, `dictcc_api` and `dictcc_static`, and all five are also listed under `definitions`.

## /definitions shape (SE2, SE3, SE5, SE6)

- **SX03** For every candidate of `POST /definitions` with `ordbokene`
  (`stille`), `lexin` (`stille`), `dictcc_static` (`fyr`) and
  `google` (`lys`):
  - candidate keys are a subset of `entry, pos, gender, definitions`, in
    order
  - every item's keys are a subset of
    `definition, complement, labels, examples`, in order
  - `definition` is an object keyed by language code
  - no key named `senses`, `sense` or `context` appears anywhere
- **SX04** No value on any SX03 call is `null`, `[]` or `{}`. Every item has
  `definition` or `examples`.
- **SX05** `dictcc_static` `fyr`: a candidate with
  `pos:"substantiv"` and `gender:"en"` holds the item
  `{"definition":{"en":"guy"},"labels":["mann","uform.","coll."]}`. No
  `labels` member anywhere contains `[`, `]`, `{` or `}`.
- **SX06** `dictcc_static` `engelsk`: one candidate with
  `gender:"en"` holding `{"definition":{"en":"English"}}`, and one with
  `gender:"et"` holding `{"definition":{"en":"English"},"labels":["ubøy."]}`.
  *Build correction 2026-12-09: the dict.cc dump tags both rows `[ling.]`,
  a domain label SE2 keeps, so the observed items are
  `{"definition":{"en":"English"},"labels":["ling."]}` and
  `…"labels":["ubøy.","ling."]}`. The criterion omitted the domain label; the
  code is right. Read SX06 as "label lists contain" (`ubøy.` on `et` only).*
- **SX07** `ordbokene` `stille` with `limit: 1` returns exactly one
  candidate. With `limit: 1, pos: "adjektiv"` that one candidate has
  `pos: "adjektiv"`.

## ordbokene /definitions (SE7)

- **SX08** `ordbokene` `stille`: exactly one `verb` candidate,
  which holds
  `{"definition":{"nb":"legge fram"},"examples":[{"nb":"stille et spørsmål"},{"nb":"stille betingelser"},{"nb":"legen har stilt en diagnose"}]}`.
- **SX09** Same call: an `adverb` candidate holds an item with
  `definition.nb` `uten bråk og uro; lydløs` whose `examples` contain
  `{"nb":"snøen falt tett og stille"}`. The `adjektiv` candidate holds the
  same definition with `{"nb":"det er et stille og fredelig sted"}`. No
  value contains `brukt som`.
- **SX10** Same call: a `substantiv` candidate with `gender:"et"` holds
  `{"definition":{"nb":"måte å stemme en fele på"},"labels":["i norsk folkemusikk"],"examples":[{"nb":"slåtten går på et spesielt stille"}]}`.
- **SX11** `ordbokene` `ta`: one `verb` candidate with ≥ 21 items.
  The first item's `examples` begins `{"nb":"ta tauet"}`, lowercase with no
  final dot. At least one item has no `examples`.
  *Build correction 2026-12-09: upstream (bm 59502, updated 2025-10-31)
  gives every `ta` definition 1–13 examples, so "at least one item has no
  `examples`" cannot hold. Observed: 25 items, all with examples, first
  `ta tauet`. The no-examples case is covered by SX19 (`den stille uke`).*
- **SX12** `ordbokene` `fyr`: no `entry` is `ta fyr`, `gi fyr` or
  `i fyr og flamme`. `et fyr` puts a `gender:"et"` candidate first.

## lexin /definitions (SE9)

- **SX13** `lexin` `stille`: exactly two candidates, `adjektiv`
  (2 items) and `verb` (3 items). The verb item `framføre, rette` has
  `examples` `[{"nb":"stille et spørsmål"},{"nb":"stille krav"}]`. The
  adjective item `uten bevegelse, helt i ro` has
  `labels:["brukes også som adverb"]`. No candidate has `pos:"adverb"`.
- **SX14** `lexin` `å stille opp`: one candidate,
  `entry:"stille opp"`, with two items. The second is
  `{"definition":{"nb":"være til hjelp og støtte for noen"},"complement":"for","examples":[{"nb":"stille opp for vennene sine"}]}`.
  No `entry` contains `(`.
- **SX15** `lexin` `ta`: an item is
  `{"definition":{"nb":"vare, pågå"},"labels":["om tid"],"examples":[{"nb":"reisen tar 20 minutter"},…]}`.
  No `definition.nb` starts with `(`.
- **SX16** `lexin` `glad`: no item has `complement`. `lexin` `fyr`
  with `lang:"en"` returns the unsupported-language error.

## /expressions (SE4, SE5, SE8, SE10)

- **SX17** `POST /expressions {query:"ta", provider:"ordbokene"}` → 200,
  top-level keys `provider, headword, candidates` in order,
  `headword:"ta"`. `GET` on `Location` returns identical bytes. All
  candidate keys are drawn from `expression, pos, definitions` (in that
  order), and no `type`, `sense`, `meanings` or `expression_examples`
  appears.
- **SX18** Same call:
  - more than 10 candidates
  - includes `ta av`, `ta for seg`, `ta seg inn`, `ta over`
  - no candidate has `pos`
  - exactly one `ta seg inn`, whose `definitions` equals
    `[{"definition":{"nb":"komme seg inn"},"examples":[{"nb":"de tok seg inn gjennom vinduet"}]},{"definition":{"nb":"få igjen krefter; samle seg"},"examples":[{"nb":"ta seg inn etter VM"}]}]`
  - `ta av` has ≥ 6 items, one of them
    `{"definition":{"nb":"gi ly"},"examples":[{"nb":"skogen tar av for vinden"}]}`
- **SX19** `/expressions` `stille`, `ordbokene`:
  - `den stille uke` has an item whose `definition.nb` starts
    `uka fra palmesøndag til påskeaften`, with no `examples`
  - exactly one candidate is `stille klokka etter noe/noen`
  - no `expression` contains `[` or `|`
  - no `definition.nb` starts `Se:`
  - `stille sitt lys under en skjeppe` is absent
- **SX20** `/expressions` `stille`, `lexin`:
  - `stille opp` is one candidate with `pos:"verb"` and two items, the
    second with `complement:"for"`
  - `framstille` has `pos:"verb"`
  - `{"expression":"ti stille!","definitions":[{"definition":{"nb":"vær stille!"}}]}`
    is present, with no `pos`
  - `stillestående`, `stilletiende` and `stillbilde` are present as bare
    `{"expression":…}` candidates
  - no `expression` contains `~`
- **SX21** `/expressions` `ta`, `lexin`: `{"expression":"ta det som det
  kommer"}` is present with no other keys. `ta av` is one candidate with
  `pos:"verb"` and 2 items.
- **SX22** Ordering, `lexin` `stille`:
  - without `pos`: no candidate lacking `definitions` precedes one that has
    them
  - with `pos:"verb"`: every `pos:"verb"` candidate precedes
    `stillestående`, which precedes any candidate with another `pos`
  - the set of `expression` values is identical with and without the hint
- **SX23** `/expressions` `ta`, `ordbokene`, `limit: 3` → exactly 3
  candidates, equal to the first 3 of the call without `limit`.
- **SX24** `{query:"zzzqqq", provider:"ordbokene"}` → 200
  `{"provider":"ordbokene","headword":"zzzqqq","candidates":[]}`.
  `provider:"bing"` → 400 naming `bing`. `lang:"en"` → 400.

## kaikki (SE11, SE12)

- **SX26** `/definitions` `kaikki` `rett`: an `adjektiv` candidate
  holding `right` and `straight`. A `substantiv` candidate with `gender:"en"`
  holding
  `{"definition":{"en":"dish, course (part of a meal)"},"examples":[{"nb":"tre retters middag","en":"three-course meal"}]}`.
  No `verb` candidate. No `definition.en` contains `imperative of`. No
  example mentions `Kunden har alltid rett` or `satte politiet på rett
  spor`.
- **SX27** `/definitions` `kaikki` `stille`: exactly one `verb`
  candidate, holding `to set`, `to ask (a question)` and the item
  `{"definition":{"en":"to calm; to still"},"labels":["transitive","archaic","medicine"],"examples":[{"nb":"han stillet det blødende såret","en":"he stilled the bleeding wound"}]}`.
  No `labels` contains `indeclinable` or `masculine`. `kaikki` `rett`
  with `lang:"de"` returns the unsupported-language error.
- **SX28** `/expressions` `kaikki` `rett`:
  - `rett og slett` has `pos:"adverb"` and an item with `definition.en`
    `plainly and simply, quite simply`
  - `loddrett` and `vannrett` are bare candidates
  - `holde tunga rett i munnen` is absent
- **SX29** `/expressions` `kaikki` `ta`: `ta vare på` and `ta knekken på`
  carry `definitions`. `godta` is bare. `ta det rolig` is absent.

## tatoeba and leipzig removed (SE13)

- **SX30** `GET /providers` names `tatoeba` and `leipzig` under no kind.
  After `alembic upgrade head` in the dev smia database, `\dt` lists neither
  `corpus_sentence` nor `corpus_collocation`. A fresh `bootstrap` run logs
  no tatoeba or leipzig step and completes.

## lang, dict.cc, google (SE14, SE15, SE16)

- **SX31** `POST /definitions {query:"fyr", lang_from:"nb", lang_to:"en",
  provider:"dictcc_static"}` → 400 naming a retired field.
  `{query:"fyr", lang:"de", provider:"dictcc_static"}` → the
  unsupported-language error. `{query:"en fyr", provider:"dictcc_static"}`
  → 200.
  `{query:"et fyr", provider:"dictcc_api"}` → the `gender:"et"` candidate's
  `definitions` is exactly one item with `definition`
  `{"en":"lighthouse","de":"Leuchtturm"}`. `{query:"å stille",
  provider:"dictcc_api"}` → the `å stille` candidate has one item with
  `definition.en` `to ask` and `definition.de` `fragen`, if NO-DE returns
  exactly one word for it.
  *Amended 2026-12-09 (operator): one word on each side merges; see SE15.*
  *Amended again 2026-12-09 (SE17): `en fyr` no longer splits; see SX36.*
- **SX32** `POST /expressions {query:"stille", provider:"dictcc_api"}`:
  - `å stille om til noe`, `å stå stille i lufta / luften`,
    `å sette / stille sitt lys under en skjeppe` and
    `Stille vann har dypest grunn.` are all present, written exactly so
  - `Sitt stille!` has exactly one item
    `{"definition":{"en":"Sit still!","de":"Sitz still!"}}`
  - `å stille om` has one item with `definition.de`
    `umschalten/umstellen` and carries `audio: true`
  - `Stille vann har dypest grunn.` has `labels:["proverb"]`
- **SX33** The same call with `provider:"dictcc_static"`: none of its
  candidates has `audio`, and every candidate has one item at most. `lys`
  with `dictcc_static` has no candidate `blid`.
- **SX34** `POST /definitions {query:"lys", provider:"google"}`: a
  `substantiv` candidate holds
  `{"definition":{"nb":"stearinlys"},"labels":["synonym"]}`,
  `{"definition":{"en":"candle"},"labels":["← lys"]}` and at least one item
  with `definition.de`. Its `nb` items precede its `en` items, which precede
  its `de` items. No candidate has `gender` or `examples`. The smia log
  shows exactly two google requests for the cold call.
  *Build correction 2026-12-09: Google returns `dict: null` for nb→de
  (checked from the smia container), so there is no `de` dictionary word
  and no `de` item; SE16 makes items from dictionary words only. Observed:
  `stearinlys` (nb) before `candle` (en), no gender or examples, exactly two
  google requests in the log. The `de` clause is upstream-dependent.*

## Try-it console (smia-ui)

- **SX25** On `/smia/` (claude-in-chrome), the kind selector lists
  `expressions` and `definitions` and does not list `examples`. Selecting
  `expressions` prefills a body that returns 200 when sent unchanged, and the
  provider picker offers `ordbokene`, `lexin`, `kaikki`, `dictcc_api` and `dictcc_static`.
- **SX36** (SE17) `POST /definitions {query:"en fyr", provider:"dictcc_api"}`:
  the `gender:"en"` candidate's `definitions` is exactly
  `[{definition:{nb:"mann/ung mann", en:"guy", de:"Typ/Kerl/Bursche"},
  labels:["uform.","coll.","ugs."]}, {definition:{nb:"brann", de:"Feuer"},
  labels:["også fig.","auch fig."]}, {definition:{nb:"fyrtøy",
  de:"Feuerzeug"}}]` (the order of words inside a `/`-joined value may
  differ with `dictcc_static`). `{query:"løper", provider:"dictcc_static"}`:
  `sjakk`/`Schach` appear only in `labels`. `POST /expressions
  {query:"gå", provider:"dictcc_static"}`: `å gå bort` has an item with
  `definition.nb` `dø` and a separate one with `definition.en`
  `to walk away`. No `labels` value anywhere equals a value in the same
  item's `definition`.
- **SX35** On `/smia/` (claude-in-chrome), the try-it form shows a "PoS
  hint" select beside Kind and Provider, with "— none —" followed by the 13
  canonical values.
  - Selecting kind `definitions` puts `"pos": "verb"` in the body and shows
    `verb` in the select.
  - Choosing "— none —" removes `pos` from the body, and Send returns 200.
  - Typing `"pos": "adjektiv"` into the body switches the select to
    `adjektiv`. Typing `"pos": "adj"` shows "— none —" and a note that `adj`
    is not canonical.
  - For `translations` the select is disabled with a note. For `links` it
    is hidden.
