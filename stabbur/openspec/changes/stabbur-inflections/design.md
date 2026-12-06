# Design — stabbur-inflections

Decided with the operator 2026-12-02 during the inflections walk. The smia side is
`smia/openspec/changes/smia-provider-unification` design IF1–IF9, and the shapes and
vocabulary are defined there.

## SI1 — Send the text, let smia read it
The inflections request is `{query, lang, pos?}` — `query` is the note's text
unmodified, `pos` the note's part of speech as the hint. The operator: "stabbur can
only send pos as a hint and does not differentiate the gender, stabbur should send the
text directly." (`query` replaces `text`, which replaced `word` — one name for every
kind, smia D2c.)

## SI2 — PoS comes from `detected`
The Prefill "pos" step uses `detected.pos` from the `/inflections` response of the
first provider in the operator's order that answers. It still fills only an empty PoS,
and Force overwrites as today. `detected` carries **no `gender`** (removed
2026-12-06): the gender is the article in `detected.lemma` and in the paradigm's
`article` slot, and stabbur reads it from there.

## SI3 — Take the first candidate
Inflections Prefill takes `candidates[0]` of the first answering provider in strict
order. stabbur does no ordering of its own.

## SI4 — Verb fields
- The four new keys sit after `perfektum` in the verb group, in the order
  `perfektum_partisipp`, `perfektum_partisipp_nøytrum`,
  `perfektum_partisipp_flertall`, `presens_partisipp`.
- Labels: "perf. partisipp", "perf. partisipp n.", "perf. partisipp fl.",
  "pres. partisipp". Exact wording and layout follow the existing verb group
  (tier 2).

## SI5 — Thirteen PoS values
A candidate's `pos` is always a **list** (smia D2); the inflections panel reads its
first value, since an inflection paradigm belongs to one part of speech.
The PoS picker offers all thirteen values. A PoS with no shape shows the existing
"No paradigm for …" notice.
