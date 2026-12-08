# Acceptance — ipa-afterfixes

> **Corrected during build (2026-12-08).** Nine expected IPA literals were
> wrong when written: seven wrote `ˈ` where the provider gives `¹` (a
> leftover from the monosyllable→`ˈ` rule **PA2 reversed**), and the rest
> used `iː`/`sæɪ` where NST stores `ɪː`/`sæ͡ɪ`. The criteria now carry the
> values the provider actually holds. Nothing was weakened — every
> correction makes a criterion *stricter* by naming the exact string.

Verified against the dev stack by calling smia directly — `POST /ipa` with
`lang:"nb"`, `Authorization: Bearer $INTERNAL_TOKEN`, against `smia-backend`
rebuilt from this change's code. A unit test passing on its own is **not** a
pass; each criterion names an observable response body. Unless a criterion
says otherwise, "the standard candidate" means the first candidate whose
`dialect` is `"standard"`, and criteria are checked once on a cold call
(`forceRefresh:true`) and once on the repeat served from the cache.

These criteria supersede `smia-provider-unification`'s P-series where they
conflict (notation marks, `tokens`, phrase assembly).

## Notation (PA1, PA2)

- **PI01** `{query:"tanken", provider:"nst"}`: no candidate's `ipa` contains
  `'` or `"` (U+0027 / U+0022). The three standard candidates' `ipa` values
  are exactly `²tɑːŋkən`, `¹tɑŋkən`, `²tɑŋkən`.
- **PI02** `{query:"brannbil", provider:"nst"}`: the standard candidate's
  `ipa` is exactly `¹brɑnːˌbɪːl` — `¹` from NOFABET's `1`, and one `ˌ` for
  the second element.
- **PI03** `{query:"vaskemaskin", provider:"nst"}`: the standard candidate's
  `ipa` is exactly `²vɑskəmɑˌʃɪːn`.
- **PI04** `{query:"sykkeltur", provider:"nst"}`: the standard candidate's
  `ipa` is exactly `¹sʏkːəlˌtʉːr` — the `¹` sits before the stressed
  syllable, not before the whole string, and `ˌ` is retained.
- **PI05** `POST /ipa/normalize {"ipa":"/²bœnːər/"}` answers
  `{"ipa":"²bœnːər"}`; `{"ipa":"\"stɪ.lːət"}` answers `{"ipa":"²stɪlːət"}`;
  `{"ipa":"'tɑː"}` answers `{"ipa":"¹tɑː"}`. No response contains `'` or `"`.
- **PI06 (monosyllables keep `¹`)** `{query:"vann", provider:"nst"}`: the
  standard candidate's `ipa` is exactly `¹vɑnː`. `{query:"opp",
  provider:"nst"}`: a standard candidate's `ipa` is exactly `¹ɔpː`.
  Neither is `ˈvɑnː` / `ˈɔpː`, and neither drops the mark.
- **PI07 (the circumflex survives)** `{query:"sole", provider:"nst"}`: the
  candidate with `dialect:"central"` has `ipa` exactly `²suːl`, and so does
  the one with `dialect:"north"`. `{query:"vise", provider:"nst"}`: **a**
  `central` candidate has `ipa` exactly `²vɪːs` (central returns three; it
  need not be the first). A one-syllable `²` is emitted, never downgraded
  to `ˈ`.

## Phrase accent (PA3)

- **PI08** `{query:"ta opp", pos:"verb", provider:"nst"}`: the `standard`,
  `east` and `central` candidates each have `ipa` whose joined form is
  `²tɑː ɔpː` — exactly one PRIMARY accent mark in the string (`¹`/`²`/`ˈ`;
  `ˌ` is not one), it is `²`, and it is on the first word.
- **PI09** The same request: the `west`, `southwest` and `north` candidates
  each have `ipa` whose joined form is `tɑː ˈɔpː` — exactly one primary
  accent mark, it is `ˈ`, and it is on the second word.
- **PI10** `{query:"ta opp", provider:"nst"}` (no `pos`): the standard
  candidate's `ipa` is still `²tɑː ɔpː` — `parse_query` supplies no verb hint
  here, but a bare multi-word query is read as verb + particle.
- **PI11 (the distinction the package exists for)**
  `{query:"ta opp", pos:"verb", provider:"nst"}` and
  `{query:"ta (på)", pos:"verb", provider:"nst"}` return **different**
  standard `ipa` values: `²tɑː ɔpː` and `¹tɑː` respectively.
- **PI12** `{query:"legge seg ned", pos:"verb", provider:"nst"}`: the standard
  candidate's `ipa` is `²lɛgːə sæ͡ɪ neː` — the accent is on the head, and
  `sæ͡ɪ` and `neː` carry no mark. The `west` candidate is `lɛgːɑ sæ͡ɪ ˈneː`:
  the accent is on `ned`, never on the reflexive.
- **PI13** `{query:"å ta opp", provider:"nst"}` and
  `{query:"ta opp", pos:"verb", provider:"nst"}` return byte-identical
  `candidates` arrays.

## Hint scope and phrase pos (PA4)

- **PI14 (the `seg` bug)** `{query:"glede seg", pos:"verb", provider:"nst"}`:
  the standard candidate's `ipa` is `²gleːdə sæ͡ɪ`. It does **not** contain
  `seːg`. The `central` candidate's `ipa` is `²gleːd sæ͡ɪ`.
- **PI15** `{query:"ta opp", pos:"verb", provider:"nst"}`: every candidate has
  `pos` equal to `["verb"]` — a JSON array, present on an assembled phrase.
- **PI16** `{query:"ta opp", provider:"nst"}` with no `pos`: every candidate
  carries a `pos` array containing `"verb"` (the head `ta` is tagged `VB` in
  NST).
- **PI17** `{query:"vannet", pos:"substantiv", provider:"nst"}`: the first
  standard candidate's `ipa` is `¹vɑnːə` and its `pos` is `["substantiv"]`.
  With `pos:"verb"` instead, the first standard candidate's `ipa` is
  `²vɑnːət` with `pos` containing `"verb"`. The two requests hit the **same**
  cache row (identical `Location` header), proving the hint is applied after
  the cache read.

## Query reading (PA5)

- **PI18** `{query:"en bil", provider:"nst"}` and
  `{query:"bil", pos:"substantiv", provider:"nst"}` return the same standard
  `ipa` (`¹bɪːl`). No candidate's `ipa` contains `ən` or `(ən)`.
- **PI19** `{query:"glede seg (over)", pos:"verb", provider:"nst"}`: the
  standard candidate's `ipa` is exactly `²gleːdə sæ͡ɪ`. It contains no `(`,
  no `)` and no `oːvər` — the complement is absent, not unstressed in
  parentheses.
- **PI20** `{query:"ta (på)", pos:"verb", provider:"nst"}`: the standard
  candidate's `ipa` is exactly `¹tɑː`, and `partial` is absent (a dropped
  complement is not a gap).

## tokens removal (PA6)

- **PI21** `{query:"ta opp", pos:"verb", provider:"nst"}`: no candidate has a
  `tokens` key. The same for `{query:"vann", provider:"nst"}` and for
  `GET /ipa/<rid>` of the `ta opp` resource.
- **PI22** `{query:"tenke på", pos:"verb", provider:"kaikki"}`: a candidate
  has `partial: true` and its `ipa` contains `…` for the word kaikki has no
  transcription for. No `tokens` key is present.

## NST part of speech (PA7)

- **PI23** `{query:"Agersborg", provider:"nst"}`: the standard candidate's
  `pos` is `["egennavn"]`. The same for `{query:"Bergen", provider:"nst"}`.
- **PI24** A SQL check against the rebuilt service's own mapping: for every
  distinct `pos` value in `nst_lexicon` beginning `PM`, `/ipa` returns
  `["egennavn"]` for at least one wordform carrying it — specifically
  `PM|person|SUR`, `PM|place|GEO`, `PM|group|COM` and `PM||UNS` each have one
  verified wordform.
- **PI25** `{query:"stillet", provider:"nst"}`: one standard candidate has
  `ipa` `²stɪlːət` and **no `pos` key at all** (NST's own row is blank); the
  other has `ipa` `¹stɪlːət` with `pos` `["substantiv"]`. No candidate carries
  `pos: []`.

## Unchanged behaviour (PA8, PA9, PA10)

- **PI26** `{query:"tanken", provider:"nst"}`: exactly three standard
  candidates are returned, all with `pos` `["substantiv"]`, and none is
  dropped or collapsed. No candidate carries a `lemma` or `feats` key.
- **PI27** `POST /ipa {query:"tanken", lemma:"tanke", lang:"nb"}` answers
  `400` with an unknown-field error — no `lemma` request field exists.
- **PI28** `{query:"bokhyllestativ", provider:"nst"}` answers
  `{candidates: []}`. The response contains no transcription assembled from
  `bokhylle` and `stativ`.
- **PI29** `{query:"stille", provider:"kaikki"}` answers `{candidates: []}`,
  and the response's `provider` is `"kaikki"` — no fallback to nst.
  `{query:"stille", provider:"nst"}` answers with candidates.
- **PI30 (full-form lookup still works)** `{query:"vannet", provider:"nst"}`
  returns candidates whose `ipa` values are the definite/participle forms
  (`¹vɑnːə`, `²vɑnːət`), not the base form `¹vɑnː`.

## Cache (PA11)

- **PI31** With a `lookup_cache` row for kind `ipa` written before this change
  (`'tɑː 'ɔpː` in its payload) present in the database, `POST /ipa
  {query:"ta opp", pos:"verb", provider:"nst"}` answers `²tɑː ɔpː` — the stale
  row is not served.
- **PI32** `GET /ipa/<rid>` of any resource created by this change returns a
  body whose `candidates` are identical to the `POST` that created it, except
  for hint ordering (the `GET` applies no hint).

## Accent scope — found in review, 2026-12-08 (PA3)

- **PI33 (secondary stress survives)** `{query:"vaskemaskin", provider:"nst"}`
  is `²vɑskəmɑˌʃɪːn`; the SAME word used as the head of a particle verb
  still contains `ˌ` in the assembled candidate. `ˌ` is never stripped by
  the phrase-accent step, on the bearer or on a deaccented word.
- **PI34 (not a particle verb -> no computed accent)**
  `{query:"en stor bil", provider:"nst"}`: the standard candidate's `ipa`
  contains **two** primary marks — each word keeps the provider's own —
  and no word has been deaccented. smia asserts no phrase prosody for a
  query PA3 does not cover.
- **PI35 (the bearer is the missing word)** The rule is about the accent
  **bearer**, which differs by dialect — so a missing particle has
  different consequences in the two dialect groups, and both halves are
  pinned here. For `{query:"ta blurfz", pos:"verb", provider:"nst"}`
  (`blurfz` has no NST entry), every candidate has `partial: true` and an
  `ipa` containing `…`, and:
  - `west`, `southwest`, `north` — the bearer IS the missing particle, so
    the candidate carries **no** primary accent mark (`tɑː …`). The mark is
    never moved onto the head to fill the gap.
  - `standard`, `east`, `central` — the bearer is the HEAD, which is
    present, so the computed compound accent IS placed (`²tɑː …`). Note
    this overrides `ta`'s own lexical `¹`: the query is read as a particle
    verb, and that reading does not depend on being able to transcribe the
    particle. (Builder's call, tier 2, 2026-12-08 — the alternative, that a
    `partial` candidate should assert no derived prosody at all, is
    defensible and the operator may reverse it.)
- **PI36 (reflexive-only phrase)** `{query:"glede seg", pos:"verb",
  provider:"nst"}`: every dialect's candidate starts with `²` (the head's
  own lexical accent, not a forced compound accent) and no candidate
  contains `ˈsæ͡ɪ`. `{query:"hjelpe hverandre", provider:"nst"}` likewise
  never places the accent on `hverandre`.
- **PI37 (repeat-call stability)** Every criterion above that names an exact
  string returns that SAME string on the 2nd and 3rd identical call, not
  only on the cold one. Specifically `{query:"glede seg", pos:"verb"}`
  returns central `²gleːd sæ͡ɪ` three times running, and a
  `forceRefresh` of `{query:"å ta opp"}` does not change what
  `{query:"ta opp"}` answers afterwards.
