# Tasks

Builds after `smia-provider-unification` + `provider-contract-unify`; before
stabbur's `stabbur-tts-audio`. Shares `parse_query` with
`inflections-afterfixes` and `ipa-afterfixes` — build after them if pending.

**Dev-data hazard, read before any test run:** the smia suite DELETES
`pygmalion_audio`, `tts_audio`, `dictcc_recording` and `lookup_cache`. Check
`SELECT count(*) FROM pygmalion_audio` = 33 350 before and after, and restore
with `import_pygmalion.run('providers/pygmalion/audio/manifest.jsonl')`. An
empty table fails every pygmalion criterion for the wrong reason.

## 1. /links, a new kind (TA13)

- [ ] 1.1 `registry.KINDS` gains `links`; `adapters/manual_link.py` registers `forvo` and `filmot` under `links` and **no longer under `tts`**
- [ ] 1.2 `POST /links {query, lang}` returns `{query, links: [{provider, url}]}` for **every** registered link provider — no `provider` field accepted or required
- [ ] 1.3 `GET /providers` reports `links`; the `tts` list holds only `dictcc_api`, `kaikki`, `pygmalion`
- [ ] 1.4 `POST /tts` with `provider: "forvo"` is a 400 unknown provider
- [ ] 1.5 No network call, no `tts_audio` row; cache it like any other kind (the URL is a pure function of the input)

## 2. Dialect, place, speaker (TA1, TA2, TA3)

- [ ] 2.1 Move the place→dialect table out of `/ipa`-private scope so `/tts` reads the SAME mapping; no second copy of the vocabulary
- [ ] 2.2 `adapters/pygmalion_tts.py`: emit `dialect` + `place`; stop putting the town in `voice`, and omit `voice` entirely
- [ ] 2.3 Order candidates by `DIALECTS`; keep every take (16 for `led`)
- [ ] 2.4 New `speaker_dialect` table + migration, keyed `(provider, speaker)` → one canonical dialect
- [ ] 2.5 `/tts` joins it; an **unassigned** speaker carries no `dialect` key — never a guess
- [ ] 2.6 A `/smia/` page listing every speaker seen (derivable from the `/tts` cache rows), assigned or not, with a dropdown that takes effect without a restart

## 3. transcript and senses (TA4, TA5, TA6)

- [ ] 3.1 `context` → `transcript` on every `/tts` provider; always present, equal to the text the recording speaks
- [ ] 3.2 `sense` → `senses`, a **list with one member per distinct gender**, grouped **per candidate over the entries THAT candidate is attached to** (never over every entry of the word — `fyr` has two recordings reading different subsets): group by mapped article ("no gender" its own group, first-appearance order), join each group's distinct sense labels with ` / ` inside one `[…]`, append `{article}`. Built from the already-parsed `Term`
- [ ] 3.3 The gender mark goes through `article_for` (`m`→`en`, `f`→`ei`, `n`→`et`, `m/f`→`en/ei`). **No `{m}`/`{f}`/`{n}` reaches a payload** — D2b is unchanged and needs no exception
- [ ] 3.4 Register labels (`uform.`, `også fig.`) are dropped; a group with neither sense nor gender contributes nothing, and `senses` is OMITTED when it would be empty — never `[]` (candidate-contract)
- [ ] 3.5 Remove the `gender` field from every `/tts` candidate; keep deriving gender INTERNALLY for ordering (5.2)
- [ ] 3.6 Grep smia for remaining `/tts` readers of `context`, `sense`, `gender` (UI, tests)

## 4. Containment matching (TA7, TA12)

- [ ] 4.1 One shared headword-equality helper: ignores `å` and a leading `en`/`ei`/`et`, does NOT ignore particles (`stille` != `stille om`). Reuse `parse_query`/`normalize_match_key`; do not invent a second normalisation
- [ ] 4.2 `adapters/dictcc_api.py`: replace DT1's exact-only filter with containment — a transcript CONTAINING the query headword survives; a subset never does
- [ ] 4.3 `adapters/pygmalion_tts.py`: delete tier 3 (`strip_trailing_particles`). Tier 2 stays — `avis` finding `ei avis` is exact under TA7
- [ ] 4.4 Confirm `strip_trailing_particles` has no other `/tts` caller before removing its use
- [ ] 4.5 pygmalion derives gender from its stored article where there is one (3 897 of 33 350 rows); `fyr` is stored bare and gets none

## 5. Superset listing and ordering (TA8, TA9, TA10)

- [ ] 5.1 Exact match → audio fetched (`sha256`). Superset match → `transcript` + `senses` + `audio: true`, **no `sha256`**, nothing downloaded
- [ ] 5.2 `/tts` gets an ordering function (it has none today — `register_lookup_routes(app, "tts", …)` passes no `order=`), applied AFTER the cache read like every other kind. Sort key, major first: `pos` matches the hint, then headword equality, then derived gender
- [ ] 5.3 The route reads the text's own PoS signal via `parse_query` when no explicit `pos` is given (IF2's rule)
- [ ] 5.4 Confirm the hint changes ORDER only — identical counts with and without it
- [ ] 5.5 Measure: a cold `{query:"rett"}` must not grow `tts_audio` by ~20 rows

## 6. Rejected field (TA11)

- [ ] 6.1 `lemma` in the body → 400, mirroring `/ipa`'s guard and the existing `gender` guard

## 7. Cache (TA14)

- [ ] 7.1 `TTS_CACHE_VERSION` in the `/tts` cache input, same mechanism as IF9/AF9/PA11, on every lookup that can produce a stale shape
- [ ] 7.2 Check the `GET /tts/<key>` dual handler (resource id vs audio sha) still resolves both after the key change

## 8. Docs and downstream

- [ ] 8.1 `docs/06-smia.md`: the `/tts` row (dialect/place, transcript, senses, no gender, containment, audio-less superset, ordering) and a new `/links` row
- [ ] 8.2 `smia/CLAUDE.md` if it describes the `/tts` candidate shape or the provider-per-call rule (`/links` is the named exception)
- [ ] 8.3 **DEFERRED — operator direction: smia only.** `stabbur/openspec/changes/stabbur-tts-audio` must still be amended to this contract **before it builds**; what it needs goes in OPERATOR-CHECKLIST.md under "owed to stabbur". Nothing under `stabbur/` is touched here
- [ ] 8.4 Batch manifest: record the dependency direction

## 9. Verification

- [ ] 9.1 Every criterion in `acceptance.md` (TT01–TT36) checked against the running dev stack, each on a cold call plus two repeats; TT10 observed in the browser
- [ ] 9.2 Full `pytest` suite green; `pygmalion_audio` restored to 33 350 afterwards
