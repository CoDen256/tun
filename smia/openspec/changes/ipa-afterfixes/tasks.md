# Tasks

Builds after `smia-provider-unification` + `provider-contract-unify`; before
stabbur's `stabbur-ipa-dialects`. Independent of `inflections-afterfixes`
except that both touch `parse_query`'s callers — build after it if both are
pending.

## 1. Notation (PA1, PA2)

- [x] 1.1 `ipa_notation.py`: `TONE_1 = "¹"`, `TONE_2 = "²"`; `_SUPERSCRIPT_TONE` no longer maps `¹`/`²` away (they ARE the target marks now — a source writing them is already normalised). `ˈ` and `ˌ` unchanged
- [x] 1.2 `adapters/_nofabet_conversion.py`: `NOFABET_TO_IPA_MAP["1"] = "¹"`, `["2"] = "²"`, `["3"] = "ˌ"` unchanged. The X-SAMPA map is untouched
- [x] 1.3 `unstress()` strips `¹`/`²`/`ˈ`/`ˌ`
- [x] 1.4 `normalise()`'s leading-ASCII-digit branch and its grave/circumflex branch emit the new marks
- [x] 1.5 **Do not add any syllable-count rule.** PA2 is explicit: a monosyllable keeps `¹`, and a monosyllabic `²` is the apocope circumflex and is real data. Add a regression test for `sole`/`vise` in central + north
- [x] 1.6 **Not needed as written.** The adapters run `normalise()` on every stored string, so the retired ASCII marks are translated on READ — no re-import, no migration, and the 6 499 monosyllabic `²` rows are untouched by construction. `NOFABET_TO_IPA_MAP` updated anyway so future imports write the new marks directly (tier 2, DECISIONS-MADE.md)

## 2. Query reading (PA5)

- [x] 2.1 `routes/ipa.py` reads the query through `parse_query` (AF5's reading) rather than `_segments`: head + particle are transcribed, `å` / article / **complement** are dropped entirely
- [x] 2.2 Retire `_SEGMENT_RE`, `_UNSTRESSED_LEAD` and the parenthesis-rendering branch of `_assemble`. A dropped complement is not a gap and must not set `partial`
- [x] 2.3 `query_variants` still drives the whole-phrase-first attempt (P3.1), now on head+particle only

## 3. Phrase accent (PA3)

- [x] 3.1 A dialect→accent-rule table next to `ipa_dialects.py`: `standard`/`east`/`central` → compound accent; `west`/`southwest`/`north` → particle accent. Name the sources in the module docstring
- [x] 3.2 `_assemble`: strip every word's citation accent mark, then place ONE mark per dialect candidate — `²` before the head's stressed syllable (compound), or `ˈ` before the particle's stressed syllable (particle accent). Every other word is bare
- [x] 3.3 A single-word query is untouched by this: it keeps the provider's own mark
- [x] 3.4 `partial` still flags a word with no transcription; the `…` placeholder stays

## 4. Hint scope and phrase pos (PA4)

- [x] 4.1 `_resolve`/`_assemble` pass the caller's `pos_hint` to `_pick_for_dialect` for the **head only**; every following word is picked with `[]`
- [x] 4.2 The assembled candidate's `pos` is the head's `pos` list, narrowed to the hint when one was given; omitted when the head has none
- [x] 4.3 Verify `glede seg` picks NST's `PN` row for `seg`, not the `VB` row

## 5. tokens removal (PA6)

- [x] 5.1 `_assemble` stops emitting `tokens`; `canonical_ipa_payload` and `_out` carry nothing named `tokens`
- [x] 5.2 Check no smia UI view or test reads `tokens`

## 6. NST part of speech (PA7)

- [x] 6.1 `adapters/nst.py` `_pos_list`: key `_NST_POS` on `raw.split("|")[0].strip().upper()`, falling back to `canonical_pos` as today
- [x] 6.2 Confirm the four observed `PM` subtypes map to `egennavn`, and that the 2 640 blank-`pos` rows still omit `pos` rather than carrying `[]`

## 7. Cache (PA11)

- [x] 7.1 Invalidate pre-change `/ipa` rows — `IPA_CACHE_VERSION = 2` carried as `"v"` in the cache input, the same mechanism AF9 used. Applied to the per-word rows too: those hold the old marks as well. Nothing to purge by hand

## 8. Docs and downstream

- [x] 8.1 `docs/06-smia.md`: the `/ipa` response shape — new marks, no `tokens`, `pos` on phrase candidates, the phrase-accent rule and its dialect table
- [x] 8.2 `smia/CLAUDE.md`: any line describing `'`/`"` as the tone marks
- [ ] 8.3 **DEFERRED — operator direction, 2026-12-08: this package stays smia-only.** `stabbur/openspec/changes/stabbur-ipa-dialects` must still be amended to this contract **before it builds**, but not here. What it needs is spelled out in OPERATOR-CHECKLIST.md under "owed to stabbur". A banner amendment was written and then reverted; nothing under `stabbur/` is touched by this change
- [x] 8.4 Update the batch manifest's build-order note so `stabbur-ipa-dialects` is recorded as depending on this change

## 9. Verification

- [ ] 9.1 Every criterion in `acceptance.md` (PI01–PI32) checked against the running dev stack, not by reading code
- [x] 9.2 Full `pytest` suite green
