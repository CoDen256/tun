## Why

`provider-contract-unify` unified `/translations` across six providers that
do two unrelated jobs. The operator review of that contract (batch
`shadow-smia-pronunciation`, package *smia afterfixes /translations*,
2026-12-08) found the endpoint is carrying both and serving neither well:

- **`google`/`bing`/`deepl` translate arbitrary text.** One rendering, no
  linguistic structure, and they will happily take a paragraph.
- **`dictcc_api`/`dictcc_static`/`lexin` look a headword up in a dictionary.**
  They need the exact citation form, they return several readings of one word,
  and a paragraph is meaningless to them.

One response shape has to describe both, so it describes neither: a machine
rendering carries a `context` naming its own engine purely so a caller can
tell it apart from a dictionary sense, and a dictionary reading carries its
sense label **inside the `text` string** (`"ball [kule]"`) — the exact
"structure encoded into a string the caller must re-parse" that
`provider-contract-unify` just removed from stabbur's `ui.js`.

Two further findings from the same review, both verified against live data
rather than argued:

- The backlog item *"dictcc should merge same text entries by joining context
  with `/`"* was **never built**. `provider-contract-unify` read it as "join
  the target *words* of one group with `/`", which is a different thing. So
  `engelsk` nb→en returns two candidates that both say `English`, and `ball`
  returns `ball [kule]` and `ball [dans]`.
- `google_translate.py`'s stated reason for ignoring Google's `dict[]`
  structure — *"its `pos` describes the English/German word, not the queried
  Norwegian one"* — is **factually wrong**. Live, with `hl=nb`, `dict[]`
  returns `pos: "adjektiv"` / `"substantiv"` on a Norwegian `base_form`, with
  Norwegian `synsets`. It groups by the **source** word's part of speech, in
  smia's own canonical vocabulary, on the call the adapter already makes.

stabbur's five queued halves and hover-translate have not been built against
this contract yet, so it can still change cheaply.

## What Changes

- **BREAKING** `/translations` splits into two kinds. `POST /definitions` is
  **ADDED** and holds `dictcc_api`, `dictcc_static`, `lexin` and `google`.
  `POST /translations` **keeps only** `google`, `bing` and `deepl`. A caller
  can no longer send a sentence to dict.cc, because dict.cc is no longer a
  provider of that kind — this replaces any request-shape guard.
- **BREAKING** `/translations` candidates carry `text` and nothing else. The
  `context` naming the engine is removed (the required top-level `provider`
  already says it), and `/translations` stops accepting the `pos` hint: with
  exactly one candidate there is nothing to order.
- **ADDED** a `/definitions` candidate is `{entry, definition, pos?, senses?}`:
  - `definition` replaces `text`, named for its kind as `/examples` names
    `example`;
  - `entry` is the provider's own source-side term **as written**
    (`fyr`, `å stille`, `stille opp (for)`) — the backlog's "what is being
    translated", and what makes the headword match auditable;
  - `pos` is a **scalar**, a named `candidate-contract` exception alongside
    `/inflections`;
  - `senses` is a list of `[a / b] {article}` strings, the same notation and
    ` / ` separator `/tts` TA5 uses;
  - there is **no `gender`** (it is the `{article}` inside `senses`) and **no
    `context`** (register abbreviations and subject tags move inside the sense
    bracket).
- **ADDED** the response carries a top-level `headword`: what smia actually
  looked up after stripping `å` and a leading article.
- **BREAKING** dict.cc entries merge by `(pos, definition)`, not by
  `(pos, gender, sense)`. Entries yielding the same target word collapse into
  one candidate whose readings stack up in `senses`. This finishes the open
  backlog item: `engelsk` → one candidate, `senses: ["{en}", "[ubøy.] {et}"]`.
- **BREAKING** the `(pos, gender)` contiguity guarantee becomes **`pos` blocks
  only**. A merged candidate can carry two genders (`ball` → `{en}` and
  `{et}`), so grouping on gender is no longer defined.
- dict.cc stays **exact headword, no superset** — explicitly *not* `/tts`'s
  containment rule (TA7). The operator's words: *"the translations for dict_cc
  has to match the headword just as before, no superset"*.
- `lexin` strips any parenthesised group from its oppslagsord before the
  headword comparison, so `stille opp (for)` answers `å stille opp`. No other
  partial match is introduced.
- `google` registers for **both** kinds. On `nb→en`/`nb→de` its `/definitions`
  candidates come from `dict[]`, with `reverse_translation` as the sense
  (`senses: ["[← lys / lett]"]`). On `nb→nb` it returns **one candidate per
  `synsets[].entry` group** — verified: that pair returns synsets only, no
  `dict[]` — which makes it a second monolingual opinion next to lexin.
- `/definitions` reads the query's own part-of-speech signal (`å stille`
  asserts *verb*), the way `/tts` TA10 and `/inflections` IF2 do.

## Capabilities

### Added Capabilities
- `definitions-api`: the new kind — request, response, per-provider rules,
  merge rule, ordering.

### Modified Capabilities
- `translate-api`: shrinks to machine translation only; the dict.cc and lexin
  requirements move to `definitions-api`; the engine-name `context` is removed.
- `candidate-contract`: `/definitions` exceptions — scalar `pos`, no `gender`,
  `definition` instead of `text`.
- `provider-catalog`: `definitions` is a kind; one provider may register for
  more than one kind.
- `norwegian-input`: a parenthesised group in a **provider's** headword is
  stripped before comparison (the query side is unchanged).
- `smia-ui`: the try-it console gains the `definitions` kind.

## Impact

- smia: `registry.py` (`KINDS`), `app.py` (the new kind's input extraction),
  `adapters/_dictcc_terms.py` (merge key, senses notation, labels),
  `adapters/dictcc_api.py`, `adapters/dictcc_static.py`,
  `adapters/lexin_translate.py`, `adapters/google_translate.py` (split into
  both kinds), `adapters/bing_translate.py`, `adapters/deepl.py`,
  `ordering.py`, `ui/ui.js` + `ui/index.html`, the `translations` cache rows
  for dictcc/lexin (now unreachable), `smia/CLAUDE.md`'s endpoint list, and
  `docs/06-smia.md`'s `/translations` row.
- **`provider-contract-unify` (unarchived) is amended twice**: its
  `translate-api` dict.cc/lexin requirements move kind, and its MT1/D2
  rationale for ignoring `dict[]` is withdrawn as factually wrong. Its
  `(pos, gender)` contiguity requirement is reversed for `/definitions`.
- **stabbur:** `smia-pure-client` and the four queued halves call
  `/translations` for dictionary data and must move to `/definitions`, read
  `definition` instead of `text`, stop splitting `[sense]` out of the string,
  and stop reading `gender`/`context`. **Owed, not built here** — the operator
  kept this package smia-only (2026-12-08), as with `/ipa`, `/tts` and
  `/inflections`.
- **hover-translate:** its `/translations` call keeps working unchanged for
  machine translation (same path, same providers; only the per-candidate
  `context` disappears). Any dictionary lookup it does must move to
  `/definitions`. **Owed, not built here.**
- Mjølnir: none. Device plane untouched.
- Builds after `smia-provider-unification` + `provider-contract-unify` (it
  amends them).
