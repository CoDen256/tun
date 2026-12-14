# Acceptance — inflections-afterfixes

Verified against the dev stack by calling smia directly — `POST /inflections`
with `lang:"nb"` via curl with `INTERNAL_TOKEN` against `smia-backend`, the
container rebuilt from this change's code. "First candidate" means
`candidates[0]`. A unit test passing on its own is not a pass. Order criteria
are checked on the **raw response bytes** (key order as sent), once on a cold
call and once on the repeat (served from the cache).

These criteria supersede `smia-provider-unification`'s IF03–IF11 where they
conflict (`lemma`→`headword`, `pos` scalar, no `gender`, `detected`, `har`/`å`).

## Shape (AF2–AF4)

- **AF01** `{query:"bil", provider:"ordbank"}`: every candidate has the keys
  `headword`, `pos`, `paradigm` and no `lemma` or `gender` key; every `pos` is a
  JSON string, never an array.
- **AF02** `{query:"kastet", provider:"ordbank"}`: no candidate's `headword` is
  `kastet`; a candidate with `pos:"verb"` has `headword:"å kaste"`; a candidate
  with `pos:"substantiv"` has `headword:"et kast"`.
- **AF03** `{query:"liten", provider:"kaikki"}`: the adjektiv candidate's
  `headword` is `liten` (no prefix).

## detected (AF5)

- **AF04** `{query:"å stille opp (med)", provider:"ordbank"}`: `detected` equals
  exactly `{"pos":"verb","lemma":"stille","particle":"opp","complement":"med"}`.
- **AF05** `{query:"å legge seg ned", provider:"ordbank"}`: `detected.particle` is
  `"seg ned"` and `detected.lemma` is `"legge"`.
- **AF06** `{query:"ta opp", provider:"ordbank"}`: `detected` equals
  `{"pos":"verb","lemma":"ta","particle":"opp"}`.
- **AF07** `{query:"ei bok", provider:"ordbank"}`: `detected` equals
  `{"pos":"substantiv","lemma":"bok","article":"ei"}`.
  `{query:"en/ei bok", provider:"ordbank"}`: `detected.article` is `"en/ei"` and
  the first candidate's `paradigm.article` is `"en/ei"`.
- **AF08** `{query:"kastet", provider:"ordbank"}`: `detected` equals exactly
  `{"lemma":"kastet"}`. The same with `pos:"verb"`: `detected` is still exactly
  `{"lemma":"kastet"}`, and the first candidate's `headword` is `å kaste`.
- **AF09** `{query:"glad (i)", provider:"ordbank"}`: `detected` equals
  `{"lemma":"glad","complement":"i"}`; no paradigm value contains ` i`.

## Paradigm content (AF1, AF6)

- **AF10** `{query:"kaste", provider:"ordbank"}`: the verb has
  `infinitiv:"å kaste"`, `perfektum` starting `har ` and containing `kastet`,
  and `presens`/`preteritum` without `å` or `har`; `perfektum_partisipp` has no
  `har`.
- **AF11** `{query:"kaste", provider:"kaikki"}`: `infinitiv` starts `å ` and
  `perfektum` starts `har `.
- **AF12** `{query:"å ta opp", provider:"ordbank"}`: the first candidate is a verb
  with `headword:"å ta opp"`, `infinitiv:"å ta opp"`, `presens:"tar opp"`,
  `preteritum:"tok opp"`, `perfektum:"har tatt opp"`, and **none** of the keys
  `presens_partisipp`, `perfektum_partisipp`, `perfektum_partisipp_nøytrum`,
  `perfektum_partisipp_flertall`.
- **AF13** `{query:"å glede seg (over)", provider:"ordbank"}`: the first verb has
  `presens:"gleder seg"` and no participle key; no value contains `over`.
- **AF14** `{query:"ta opp", provider:"kaikki"}`: the first candidate is kaikki's
  own `ta opp` entry (`headword:"å ta opp"`); any participle slots it has are
  kaikki's forms, not `<form> opp` built by suffixing.

## Order (AF7)

- **AF15** `{query:"bok", provider:"ordbank"}`: in the raw response, each
  candidate's paradigm keys appear exactly as
  `article, sg_indef, sg_def, pl_indef, pl_def` — on the first call and on the
  repeat.
- **AF16** `{query:"kaste", provider:"ordbank"}`: the verb paradigm's keys appear
  exactly as `infinitiv, presens, preteritum, perfektum, presens_partisipp,
  perfektum_partisipp, perfektum_partisipp_nøytrum, perfektum_partisipp_flertall`
  — first call and repeat.
- **AF17** `{query:"liten", provider:"ordbank"}`: the adjektiv paradigm's keys
  appear as `positiv, nøytrum, flertall, komparativ, superlativ` (those
  present, in that relative order) — first call and repeat.

## Collapse (AF8)

- **AF18** `{query:"stille", provider:"ordbank"}`: no two candidates are equal as
  JSON (same headword, pos and paradigm collapse into one); at least two
  candidates have `pos:"verb"` and those verbs' paradigms differ. The adjectives
  `stille` and `still` (matched via its form `stille`) are different lemmas and
  stay as two candidates. *(Reworded 2026-12-07 by the operator: the original
  "exactly one adjective" was a false premise — they are not homographs of one lemma.)*

- **AF19** `{query:"bok", provider:"ordbank"}`: still exactly two substantiv
  candidates (`bøker` and `boker`) — collapse does not merge differing homographs.

## Never a filter (X3 unchanged)

- **AF20** `{query:"kastet", provider:"ordbank"}` with `pos:"verb"` and with
  `pos:"substantiv"`: identical candidate sets (as JSON multisets), different
  first candidate.
