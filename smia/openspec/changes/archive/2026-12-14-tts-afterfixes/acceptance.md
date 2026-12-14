# Acceptance — tts-afterfixes

Verified against the dev stack by calling smia directly — `POST /tts` /
`POST /links` with `lang:"nb"`, `Authorization: Bearer $INTERNAL_TOKEN`,
against `smia-backend` rebuilt from this change's code. A unit test passing
on its own is **not** a pass; each criterion names an observable response
body or a visible UI state.

**Run every criterion on a cold call (`forceRefresh: true`) AND on at least
two identical repeats.** The `/ipa` package's whole defect class was
invisible on the first call.

**Before testing, confirm the dev data is intact:**
`SELECT count(*) FROM pygmalion_audio` must be **33 350**, not 2. The smia
test suite deletes this table (`test_pygmalion_tts.py`,
`test_import_pygmalion.py`) along with `tts_audio`, `dictcc_recording` and
`lookup_cache`. Restore with
`python -c "from scripts import import_pygmalion;
import_pygmalion.run('providers/pygmalion/audio/manifest.jsonl')"` before
judging anything — an empty table fails every pygmalion criterion for the
wrong reason.

These criteria supersede `provider-contract-unify`'s DT1 where they conflict.

## /links (TA13)

- **TT01** `POST /links {query:"hygge", lang:"nb"}` answers `200` with
  `links` holding **both** providers in one response:
  `{"provider":"forvo","url":"https://forvo.com/word/hygge/#no"}` and
  `{"provider":"filmot","url":"https://filmot.com/search/hygge/1?gridView=1&lang=no"}`.
  No `provider` field is required in the request.
- **TT02** `POST /links {query:"jeg er norsk", lang:"nb"}`: the filmot URL
  wraps the phrase in `%22` at both ends; a single-word query does not.
- **TT03** `GET /providers` lists `links` as a kind with `forvo` and
  `filmot`, and the `tts` list contains **neither** — it holds only
  `dictcc_api`, `kaikki`, `pygmalion`.
- **TT04** `POST /tts {query:"hygge", lang:"nb", provider:"forvo"}` answers
  `400` naming `forvo` as an unknown `/tts` provider.
- **TT05** No `/links` call creates a row in `tts_audio` or makes a network
  request; the response is identical on a cold and a cached call.

## dialect, place and speaker (TA1, TA2, TA3)

- **TT06** `{query:"vann", provider:"pygmalion"}`: every candidate carries
  `dialect` (one of `standard, east, southwest, west, central, north`) and
  `place`. **No candidate carries a town in `voice`**, and `voice` is absent
  for pygmalion.
- **TT07** The same response: Oslo → `east`; Elverum → `east`; Stavanger →
  `southwest`; Bergen → `west`; Trondheim → `central`; Malm → `central`;
  Tromsø → `north`; Sandnessjøen → `north`.
- **TT08** `{query:"led", provider:"pygmalion"}` returns **16** candidates
  (2 takes × 8 places) — none dropped — with `dialect` values in the order
  `east, southwest, west, central, north`.
- **TT09** `{query:"rett", provider:"dictcc_api"}` with no speaker assigned:
  the candidate carries `voice:"mtbboy1993"` and **no `dialect`** and **no
  `place`** key.
- **TT10** On the `/smia/` speakers page, `mtbboy1993` is listed as seen and
  unassigned. After assigning it `east` in the UI, `{query:"rett",
  provider:"dictcc_api"}` carries `dialect:"east"` — **observed in the
  browser, then in the response**, with no restart.
- **TT11** The `speaker_dialect` row is keyed `(provider, speaker)`:
  assigning `mtbboy1993` under `dictcc_api` does not affect a same-named
  speaker under another provider.

## transcript and senses (TA4, TA5, TA6)

- **TT12** `{query:"avis", provider:"pygmalion"}`: every candidate has
  `transcript:"ei avis"`. **No `/tts` response from any provider contains a
  `context` key.**
- **TT13** `{query:"bil", provider:"dictcc_api"}`: `transcript:"bil"` —
  present even when it equals the query.
- **TT14 (entries sharing a gender merge, per candidate)**
  `{query:"fyr", provider:"dictcc_api"}` returns **two** candidates (two
  recordings). For **each** of them: `senses` has **exactly one member per
  distinct gender** — no two members end in the same `{…}` — and each
  candidate has one member ending `{en}` and one ending `{et}`, because both
  recordings are attached to entries of both genders. The `{en}` member
  joins that candidate's own masculine sense labels with ` / ` inside one
  `[…]`; one candidate's is `[mann / fyrtøy] {en}` and the other's is
  `[mann / brann / ung mann / fyrtøy] {en}`. No member of any candidate
  contains `uform.`, `også fig.`, `{m}`, `{f}` or `{n}`.
  **Grouping is per candidate** — a candidate never shows a sense label from
  an entry it is not attached to.
- **TT15** `{query:"rett", provider:"dictcc_api"}`: `senses` is exactly
  `["[direkte / riktig]", "[domstol] {en}"]` — the genderless entries merge
  into one member, the `{en}` entries into another.
- **TT15b** `{query:"stille", provider:"dictcc_api"}`: the candidate whose
  `transcript` is `stille` carries **no `senses` key** (its only entry has
  neither sense nor gender) — never `senses: []`. The candidate whose
  `transcript` is `å stille` has `senses` exactly `["[et spørsmål]"]`.
  `{query:"bil"}`: `senses` is exactly `["{en}"]`.
- **TT16** No `/tts` candidate from any provider carries a `gender` key, and
  none carries a singular `sense` key.
- **TT17 (gender is still readable)** For `{query:"fyr",
  provider:"dictcc_api"}`, each candidate shows both `{en}` and `{et}`
  members, so the operator can see `fyr` has a neuter reading at all — the
  information `gender` used to carry is not lost by dropping the field. For
  `{query:"avis", provider:"pygmalion"}` the article is visible in
  `transcript` (`ei avis`).

## Containment matching (TA7, TA12)

- **TT18 (supersets offered)** `{query:"stille", provider:"dictcc_api"}`
  returns candidates whose `transcript` includes `å stille om` **and** at
  least six further expressions containing `stille`. Before this change the
  response held two candidates.
- **TT19 (subsets never)** `{query:"stille opp", provider:"pygmalion"}`
  answers `{"candidates": []}` and returns **no** candidate whose
  `transcript` is `stille`.
- **TT20** `{query:"stille om", provider:"dictcc_api"}`: no candidate has
  `transcript` equal to `stille` or `å stille`.
- **TT21 (articles ignored, particles not)** `{query:"avis"}` and
  `{query:"ei avis"}` against pygmalion return the same 9 candidates.
  `{query:"å stille"}` and `{query:"stille"}` against dict.cc both treat
  `å stille` as an exact match. TT19 and TT20 still hold.
- **TT22** `{query:"fyr", provider:"pygmalion"}` returns candidates whose
  `transcript` is `fyr`, and **no** candidate carries a gender signal —
  pygmalion stores the word bare and nothing is guessed.

## Superset listing, not downloading (TA8)

- **TT23** `{query:"stille", provider:"dictcc_api", forceRefresh:true}`:
  every superset candidate has `audio: true` and **no `sha256`**; every exact
  candidate has `sha256` and no `audio` key.
- **TT24** The same cold call completes in **under 3 seconds**, and
  `SELECT count(*) FROM tts_audio` rises by **at most the number of exact
  candidates** (2), not by the number of supersets. Measure before and after.
- **TT25** `{query:"rett", provider:"dictcc_api", forceRefresh:true}` grows
  `tts_audio` by at most 1 — `rett og slett`, `å ha rett`, `rett vinkel` and
  `Kunden har alltid rett.` appear as `audio: true` candidates, not
  downloads.
- **TT26** `{query:"å stille om", provider:"dictcc_api"}` returns one
  candidate **with** `sha256`, and `GET /tts/<that sha256>` answers raw audio
  bytes with an `audio/*` content type.

## Ordering and hint (TA9, TA10)

- **TT27** `{query:"stille", pos:"verb", provider:"dictcc_api"}`: the first
  candidate's `transcript` is `å stille`. A candidate whose `transcript` is
  `å stille om` sorts after it, and every candidate whose `pos` lacks `verb`
  sorts after both.
- **TT28** `{query:"stille", pos:"adjektiv", provider:"dictcc_api"}`: the
  first candidate's `pos` contains `adjektiv`. **Same candidate count** as
  TT27 — ordering only, nothing withheld.
- **TT29 (the text's own signal)** `{query:"å stille", provider:"dictcc_api"}`
  with **no** `pos` field: the first candidate's `pos` contains `verb`.
  Before this change the adjective came first.
- **TT30 (gender is a tie-break, and may legitimately not break the tie)**
  `{query:"et fyr", provider:"dictcc_api"}` and `{query:"en fyr",
  provider:"dictcc_api"}` return the **same candidates in the same order** —
  both `fyr` recordings are attached to entries of both genders, so the
  gender key cannot separate them, and nothing is reordered on a signal that
  does not discriminate. Candidate **counts are identical** to
  `{query:"fyr"}`. Gender ordering is verified instead on a word where the
  candidates differ in gender: pick any query whose dict.cc candidates carry
  disjoint `{…}` members and confirm the one matching the query's article
  sorts first, with pos and headword equal.

## Rejected field (TA11)

- **TT31** `POST /tts {query:"bil", lemma:"bil", lang:"nb"}` answers **400**
  naming `lemma`. `{query:"bil", gender:"m"}` still answers 400 for `gender`.

## Cache (TA14)

- **TT32** A `lookup_cache` row for kind `tts` written before this change
  (carrying `context`, no `transcript`) is **not served**: a normal request
  answers the new shape. The pre-change `input_hash` is unreachable because
  the cache input carries `TTS_CACHE_VERSION`.
- **TT33** `{query:"vann", provider:"pygmalion"}` answers byte-identically on
  the 1st, 2nd and 3rd call, and a `forceRefresh` of `{query:"vatn"}` does
  not change what `{query:"vann"}` answers afterwards.

## Unchanged behaviour

- **TT34** `{query:"rett", pos:"adjektiv"}` and `{query:"rett",
  pos:"substantiv"}` against dict.cc both return the same single **exact**
  candidate, its `pos` listing `substantiv`, `adverb` and `adjektiv`. (The
  `rett` bug stays fixed.)
- **TT35** `{query:"å rense", provider:"dictcc_api"}` returns exactly one
  exact candidate, not one per language pair.
- **TT36** `{query:"bil", provider:"kaikki"}` answers `{"candidates": []}`
  with `provider:"kaikki"` — no fallback. kaikki's thin coverage is not a
  failure.
