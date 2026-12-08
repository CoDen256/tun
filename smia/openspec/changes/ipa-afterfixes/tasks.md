# Tasks

Builds after `smia-provider-unification` + `provider-contract-unify`; before
stabbur's `stabbur-ipa-dialects`. Independent of `inflections-afterfixes`
except that both touch `parse_query`'s callers — build after it if both are
pending.

## 1. Notation (PA1, PA2)

- [ ] 1.1 `ipa_notation.py`: `TONE_1 = "¹"`, `TONE_2 = "²"`; `_SUPERSCRIPT_TONE` no longer maps `¹`/`²` away (they ARE the target marks now — a source writing them is already normalised). `ˈ` and `ˌ` unchanged
- [ ] 1.2 `adapters/_nofabet_conversion.py`: `NOFABET_TO_IPA_MAP["1"] = "¹"`, `["2"] = "²"`, `["3"] = "ˌ"` unchanged. The X-SAMPA map is untouched
- [ ] 1.3 `unstress()` strips `¹`/`²`/`ˈ`/`ˌ`
- [ ] 1.4 `normalise()`'s leading-ASCII-digit branch and its grave/circumflex branch emit the new marks
- [ ] 1.5 **Do not add any syllable-count rule.** PA2 is explicit: a monosyllable keeps `¹`, and a monosyllabic `²` is the apocope circumflex and is real data. Add a regression test for `sole`/`vise` in central + north
- [ ] 1.6 Re-run the NST import (or migrate in place) so `nst_lexicon.ipa` and `nst_dialect.ipa` carry the new marks; confirm the 6 499 monosyllabic `²` rows survive

## 2. Query reading (PA5)

- [ ] 2.1 `routes/ipa.py` reads the query through `parse_query` (AF5's reading) rather than `_segments`: head + particle are transcribed, `å` / article / **complement** are dropped entirely
- [ ] 2.2 Retire `_SEGMENT_RE`, `_UNSTRESSED_LEAD` and the parenthesis-rendering branch of `_assemble`. A dropped complement is not a gap and must not set `partial`
- [ ] 2.3 `query_variants` still drives the whole-phrase-first attempt (P3.1), now on head+particle only

## 3. Phrase accent (PA3)

- [ ] 3.1 A dialect→accent-rule table next to `ipa_dialects.py`: `standard`/`east`/`central` → compound accent; `west`/`southwest`/`north` → particle accent. Name the sources in the module docstring
- [ ] 3.2 `_assemble`: strip every word's citation accent mark, then place ONE mark per dialect candidate — `²` before the head's stressed syllable (compound), or `ˈ` before the particle's stressed syllable (particle accent). Every other word is bare
- [ ] 3.3 A single-word query is untouched by this: it keeps the provider's own mark
- [ ] 3.4 `partial` still flags a word with no transcription; the `…` placeholder stays

## 4. Hint scope and phrase pos (PA4)

- [ ] 4.1 `_resolve`/`_assemble` pass the caller's `pos_hint` to `_pick_for_dialect` for the **head only**; every following word is picked with `[]`
- [ ] 4.2 The assembled candidate's `pos` is the head's `pos` list, narrowed to the hint when one was given; omitted when the head has none
- [ ] 4.3 Verify `glede seg` picks NST's `PN` row for `seg`, not the `VB` row

## 5. tokens removal (PA6)

- [ ] 5.1 `_assemble` stops emitting `tokens`; `canonical_ipa_payload` and `_out` carry nothing named `tokens`
- [ ] 5.2 Check no smia UI view or test reads `tokens`

## 6. NST part of speech (PA7)

- [ ] 6.1 `adapters/nst.py` `_pos_list`: key `_NST_POS` on `raw.split("|")[0].strip().upper()`, falling back to `canonical_pos` as today
- [ ] 6.2 Confirm the four observed `PM` subtypes map to `egennavn`, and that the 2 640 blank-`pos` rows still omit `pos` rather than carrying `[]`

## 7. Cache (PA11)

- [ ] 7.1 Invalidate pre-change `/ipa` rows (purge or key version — tier 2, builder's choice, same as IF9/AF9)

## 8. Docs and downstream

- [ ] 8.1 `docs/06-smia.md`: the `/ipa` response shape — new marks, no `tokens`, `pos` on phrase candidates, the phrase-accent rule and its dialect table
- [ ] 8.2 `smia/CLAUDE.md`: any line describing `'`/`"` as the tone marks
- [ ] 8.3 **Amend `stabbur/openspec/changes/stabbur-ipa-dialects`** — proposal, specs and acceptance — to this contract before it builds: `¹`/`²` instead of `'`/`"`, no `tokens`, `pos` present on phrase candidates, complement absent from the transcription
- [ ] 8.4 Update the batch manifest's build-order note so `stabbur-ipa-dialects` is recorded as depending on this change

## 9. Verification

- [ ] 9.1 Every criterion in `acceptance.md` (PI01–PI32) checked against the running dev stack, not by reading code
- [ ] 9.2 Full `pytest` suite green
