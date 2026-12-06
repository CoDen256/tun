# Acceptance criteria — provider-contract-unify

The review contract for the build phase. Every criterion is an observable
end state, confirmed against the running service in dev compose (`cd smia
&& docker compose up`, which publishes port 5055) with a real HTTP request
(`curl` with the internal bearer token), never by reading code or trusting
a log line. An agent that did not write the code verifies these.

dict.cc criteria query the real dict.cc backend (outbound network
required) — the defect class here is "our parser and the real payload
disagree". Send `forceRefresh: true` on the first call of each so a
pre-change cached payload cannot answer.

---

## Item — /translations · dictcc_api (locked 2026-12-02)

1. `POST /translations {query:"en fyr", lang_from:"nb", lang_to:"en", provider:"dictcc_api"}`:
   the first candidate is `{text:"guy", pos:["substantiv"], gender:"en", …}`;
   a candidate with text `lighthouse` and `gender:"et"` follows.
   No candidate in any response carries a `best` or `pick` key.
2. Same with `query:"et fyr"`: the first candidate's text is `lighthouse`,
   `gender:"et"`; `guy` follows it.
3. Same with `query:"et fyr"` (the article is the only gender hint, D2b): the first candidate is
   `lighthouse`. Without an article in `query`: no candidate's text contains `Fire away`,
   `catch fire` or `a light`.
4. `{query:"stille", lang_from:"nb", lang_to:"en", provider:"dictcc_api", pos:"adjektiv"}`:
   the first candidate has `pos:["adjektiv"]` and text exactly
   `quiet/still/silent` (in that order). No candidate's text is
   `to feature`, `to set the clock`, `Sit still!` or `to hover`.
5. Same request with `pos:["verb"]`: the first candidate has `pos:["verb"]`,
   text `to ask [et spørsmål]`; the `quiet/still/silent`
   candidate is still present, after it.
6. Same request without `pos`: the same set of candidate texts as in 4/5.
   No candidate's `context` starts with `[` followed by `noun`, `verb`,
   `adj` or `adv`.
7. `{query:"fyr", lang_from:"nb", lang_to:"de", provider:"dictcc_api", pos:"substantiv"}`:
   the first four candidates are, in order, `Typ/Kerl [mann]`,
   `Feuer [brann]`, `Bursche [ung mann]`, `Feuerzeug [fyrtøy]` — each
   `pos:["substantiv"]`, `gender:"en"`; a `Leuchtturm` candidate
   (`gender:"et"`) follows. The strings `{`, `[ugs.]`,
   `uform.` and `også fig.` appear nowhere in any `text`; `ugs.` appears
   in the `Typ/Kerl [mann]` candidate's `context`. The same request
   **without** `pos` returns the same order (the m group leads on usage).
8. `{query:"å rense", lang_from:"nb", lang_to:"en", provider:"dictcc_api"}`: exactly
   one candidate, `pos:["verb"]`, text `to clean/to purify`.
9. `{query:"stille ut", lang_from:"nb", lang_to:"en", provider:"dictcc_api"}`: a
   candidate with text `to feature` is returned.
10. `{query:"ei bok", lang_from:"nb", lang_to:"de", provider:"dictcc_api"}`: the
    first candidate is `Buch` (`gender:"en/ei"`), followed by
    `Buche [slekt Fagus]` (same m/f group); no candidate contains `E-Book`
    or `Psalter`.
11. `{query:"lys", lang_from:"nb", lang_to:"en", provider:"dictcc_api", pos:"adjektiv"}`:
    candidates `bright` and `fair [om farge]` are the first two candidates (the leading adjektiv group);
    `light` (`substantiv`, `n`) follows them.
12. Repeating request 4 with only `pos` changed returns within 300 ms and
    the smia logs show no new outbound dict.cc request (ordering is
    applied after the cache read).
13. Any `/translations` response from `google`, `bing` or `lexin` for
    `stille` has its candidates ordered with each (pos, gender) group contiguous.

## Item — /translations · dictcc_static (locked 2026-12-02)

Local data only — no network needed.

14. `{query:"fyr", lang_from:"nb", lang_to:"de", provider:"dictcc_static", pos:"substantiv"}`:
    the `substantiv`/`m` candidates are exactly the four texts
    `Typ/Kerl [mann]`, `Feuer [brann]`, `Bursche [ung mann]`,
    `Feuerzeug [fyrtøy]` (adjacent, in dump order), each `pos:["substantiv"]`, `gender:"en"`; a `Leuchtturm` candidate with `gender:"et"` follows them;
    no `text` contains `{`, `[ugs.]` or `uform.`.
15. `{query:"et fyr", lang_from:"nb", lang_to:"en", provider:"dictcc_static"}`: the
    first candidate is `lighthouse`, `gender:"et"`, and its
    `context` contains `naut.`; `guy` follows.
16. `{query:"rett", lang_from:"nb", lang_to:"en", provider:"dictcc_static", pos:"adjektiv"}`:
    the first candidate has `pos:["adjektiv"]` and text `right/straight`;
    a `dish` candidate (`substantiv`, `m`) follows, its `context`
    containing `gastr.`.
17. Pick any `adj adv` row from `providers/dict/no-en.txt` (e.g. `grep -P
    "\tadj adv\t" no-en.txt | head -1`) and query its Norwegian word with
    `pos:["adverb"]`: the first candidate has `pos:["adverb"]` and contains
    that row's target word; the same query with `pos:["adjektiv"]` puts an
    `adjektiv` candidate containing it first.

## Item — /translations · lexin (locked 2026-12-03)

Live LEXIN; `forceRefresh: true` on first call.

18. `{query:"en fyr", lang_from:"nb", lang_to:"nb", provider:"lexin"}`: the first two
    candidates are `en mann, en kar` and `flamme, ild; et brennende materiale`,
    both `pos:["substantiv"]`, `gender:"en"`; `en mann, en kar` has `uformelt`
    in its `context`; the third is `et lysende tårn som skal vise vei for
    trafikken (til sjøs)` with `gender:"et"`. No other candidate exists (no
    `brann`, `fyre`, `fyrstikk`, `ildsfarlig`, `antenne`, `påtent`
    definition).
19. Same with `query:"et fyr"`: the first candidate is the `et lysende tårn …`
    definition, `gender:"et"`.
20. `{query:"stille", lang_from:"nb", lang_to:"nb", provider:"lexin", pos:"adjektiv"}`:
    the first two candidates are `uten bevegelse, helt i ro` and `som ikke
    snakker eller gir lyd fra seg, taus; rolig, fredelig`, both
    `pos:["adjektiv"]`; then three `pos:["verb"]` candidates; none is a
    definition of `framstille`, `stille opp`, `stille inn` or `stille ut`.
    No candidate's `pos` is `verb_no_partisipp`.
21. `{query:"stille ut", lang_from:"nb", lang_to:"nb", provider:"lexin"}`: exactly one
    candidate, `vise for publikum`, `pos:["verb"]`.
22. `{query:"ei bok", lang_from:"nb", lang_to:"nb", provider:"lexin"}`: the first
    candidate has `gender:"en/ei"`.
23. `{query:"fyr", lang_from:"nb", lang_to:"en", provider:"lexin"}` returns the
    unsupported-pair error (HTTP 4xx, same shape as other unsupported pairs),
    and `GET /providers` still lists `lexin` under `translations`.

## Item — /translations · google, bing, deepl (locked 2026-12-06)

24. `{query:"fyr", lang_from:"nb", lang_to:"en", provider:"google"}` returns exactly
    one candidate; its keys are `text` and `context` only — no `pos`, no
    `gender`, no `sense` — and `context` is `Google Translate`. The same
    holds for `bing` (`Bing Translator`) and `deepl` (`DeepL`).
25. The same request with `pos:"substantiv"` added returns a byte-identical
    body, and `pos` appears nowhere in the response. A request carrying a
    `gender` field is rejected as an unknown field (D2b: no kind takes one).

## Item — /tts · type-wide (locked 2026-12-06)

26. `POST /tts {query:"å stille", lang:"nb", provider:"dictcc_api"}` and
    `{text:"stille", …}` return the same candidate list (the base form is
    reduced in smia).
27. `{query:"en bil", lang:"nb", provider:"pygmalion"}` and
    `{text:"bil", …}` likewise.
28. `{query:"husene", lang:"nb", provider:"kaikki"}` returns
    `{provider:"kaikki", candidates: []}` — HTTP 200, no error — and the
    response contains no recording of `hus`.
29. `{query:"rett", lang:"nb", provider:"dictcc_api", pos:"adjektiv"}` is
    accepted (HTTP 200) where it previously rejected the field, and
    `GET /providers` still lists all five `/tts` providers
    (`dictcc_api`, `kaikki`, `pygmalion`, `forvo`, `filmot`).
30. `{query:"hus", lang:"nb", provider:"forvo"}` returns
    `{candidates: [], url: "https://forvo.com/word/hus/#no"}` and
    `{query:"fastsatt av", lang:"nb", provider:"filmot"}` still carries
    `%22` at both ends of the query — unchanged by this change.

## Item — /tts · dictcc_api (locked 2026-12-06)

Live dict.cc; `forceRefresh: true` on the first call of each.

31. `{query:"rett", lang:"nb", provider:"dictcc_api"}` returns **exactly
    one** candidate. It has `source:"human"`, `voice:"mtbboy1993"`,
    `context:"rett"`, `pos` containing all three of `substantiv`,
    `adverb` and `adjektiv`, `gender:["en"]`, and a `sense` string holding
    `riktig`, `direkte` and `domstol` joined with ` / `.
32. No candidate of that response has a `context` of `rett og slett`,
    `å ha rett`, `rett vinkel`, `rett fram`, `rett frem`,
    `å gi rett`, `å snakke rett fra leveren` or `Kunden har alltid rett.`
33. The same request with `pos:"adjektiv"` returns that candidate first
    (it is the only one), and with `pos:"substantiv"` the body is
    identical — the hint removed nothing.
34. `{query:"stille", lang:"nb", provider:"dictcc_api"}` returns exactly one
    candidate, `context:"stille"`, `pos` containing `adjektiv`; no
    candidate has a `context` of `å stille om`, `å stille ut`,
    `Sitt stille!`, `Ti nå stille!` or `å stille et spørsmål`.
35. Running request 34 twice with `forceRefresh: true` both times returns
    the **same** `sha256` both times (the `rec_id → sha256` memo), even
    though dict.cc serves two encodings of that take.
36. `{query:"stille om", lang:"nb", provider:"dictcc_api"}` returns exactly
    one candidate with `context:"å stille om"` — not two candidates with
    two different `sha256` values for the same recording.
37. `GET /tts/{sha256}` for the candidate of 31 returns audio bytes with an
    `audio/*` content type.

## Item — /tts · kaikki (locked 2026-12-06)

38. `{query:"hus", lang:"nb", provider:"kaikki"}` returns **one** candidate
    (not one per PoS row), with `source:"human"` and with no `pos` and no
    `gender` key at all.
39. `{query:"Hus", lang:"nb", provider:"kaikki"}` returns the same
    candidate as 38.
40. For a word whose kaikki sound item carries dialect `tags` (e.g. `lys`,
    tags `["Fredrikstad","dialectal"]`), the candidate carries
    `voice:"Fredrikstad"`; for a word whose only recording is a
    boilerplate filename (e.g. `abort`), the candidate carries neither
    `voice` nor `context`.
41. `{query:"hus", lang:"nb", provider:"kaikki", pos:"substantiv"}` returns
    a body identical to 38.

## Item — /tts · pygmalion, forvo, filmot (locked 2026-12-06)

42. `{query:"led", lang:"nb", provider:"pygmalion"}` returns the same
    candidates, in the same order, with the same keys as before this
    change (Oslo first, `voice` = dialect, `context` only on a fuzzy
    tier) — the provider is untouched.
43. `{query:"avis", lang:"nb", provider:"pygmalion"}` still carries
    `context:"ei avis"` on its candidates (fuzzy tier 2 intact).

## Item — cross-kind unification review (locked 2026-12-06)

44. Every kind's identifying request field is `query`: a request sending
    `text` (or `word` to `/inflections`) is rejected as a missing-field
    error, for all five kinds.
45. `/translations` accepts `lang_from`/`lang_to` and rejects `from`/`to`.
46. No kind accepts a `gender` request field: `/translations`, `/tts`,
    `/examples` and `/ipa` each reject one as an unknown field, and the
    gender ordering they used it for still happens from the article in
    `query` (`et fyr` leads with the neuter senses).
47. `pos` is a list on every candidate of every kind — `/translations`,
    `/examples`, `/inflections`, `/ipa`, `/tts` — including when it holds
    one value, and is absent (never `[]`) where the provider attributes
    none.
48. Every reported gender, on every kind, is a **list** whose every element
    is one of `en`, `ei`, `et`, `en/ei`; the strings `"m"`, `"f"`, `"n"`,
    `"m/f"` appear in no response body, and no response holds a pre-joined
    gender string such as `"en / et"`.
49. `/inflections` responses carry `detected: {pos, lemma}` with **no**
    `gender` key, and a noun's `detected.lemma` carries its article
    (`en bil`).
50. `/ipa` answers `{provider, candidates: [...]}` with `dialect` on each
    candidate and **no** `groups` object; the candidates appear in the
    fixed dialect order `standard, east, southwest, west, central, north`,
    and a dialect with no transcription contributes no candidate.
51. A query already cached under one `pos` hint, re-sent with a different
    hint, is answered from the cache: the provider's request count
    (observable in the provider's own log or by a network-blocked run)
    does not increase, and the candidate set is identical.
52. Every `/tts` candidate of every provider carries `source: "human"`.
