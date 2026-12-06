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

1. `POST /translations {text:"en fyr", from:"nb", to:"en", provider:"dictcc_api"}`:
   the first candidate is `{text:"guy", pos:"substantiv", gender:"m", …}`;
   a candidate with text `lighthouse` and `gender:"n"` follows.
   No candidate in any response carries a `best` or `pick` key.
2. Same with `text:"et fyr"`: the first candidate's text is `lighthouse`,
   `gender:"n"`; `guy` follows it.
3. Same with `text:"fyr"` and `gender:"n"`: the first candidate is
   `lighthouse`. Without `gender`: no candidate's text contains `Fire away`,
   `catch fire` or `a light`.
4. `{text:"stille", from:"nb", to:"en", provider:"dictcc_api", pos:"adjektiv"}`:
   the first candidate has `pos:"adjektiv"` and text exactly
   `quiet/still/silent` (in that order). No candidate's text is
   `to feature`, `to set the clock`, `Sit still!` or `to hover`.
5. Same request with `pos:"verb"`: the first candidate has `pos:"verb"`,
   text `to ask [et spørsmål]`; the `quiet/still/silent`
   candidate is still present, after it.
6. Same request without `pos`: the same set of candidate texts as in 4/5.
   No candidate's `context` starts with `[` followed by `noun`, `verb`,
   `adj` or `adv`.
7. `{text:"fyr", from:"nb", to:"de", provider:"dictcc_api", pos:"substantiv"}`:
   the first four candidates are, in order, `Typ/Kerl [mann]`,
   `Feuer [brann]`, `Bursche [ung mann]`, `Feuerzeug [fyrtøy]` — each
   `pos:"substantiv"`, `gender:"m"`; a `Leuchtturm` candidate
   (`gender:"n"`) follows. The strings `{`, `[ugs.]`,
   `uform.` and `også fig.` appear nowhere in any `text`; `ugs.` appears
   in the `Typ/Kerl [mann]` candidate's `context`. The same request
   **without** `pos` returns the same order (the m group leads on usage).
8. `{text:"å rense", from:"nb", to:"en", provider:"dictcc_api"}`: exactly
   one candidate, `pos:"verb"`, text `to clean/to purify`.
9. `{text:"stille ut", from:"nb", to:"en", provider:"dictcc_api"}`: a
   candidate with text `to feature` is returned.
10. `{text:"ei bok", from:"nb", to:"de", provider:"dictcc_api"}`: the
    first candidate is `Buch` (`gender:"m/f"`), followed by
    `Buche [slekt Fagus]` (same m/f group); no candidate contains `E-Book`
    or `Psalter`.
11. `{text:"lys", from:"nb", to:"en", provider:"dictcc_api", pos:"adjektiv"}`:
    candidates `bright` and `fair [om farge]` are the first two candidates (the leading adjektiv group);
    `light` (`substantiv`, `n`) follows them.
12. Repeating request 4 with only `pos` changed returns within 300 ms and
    the smia logs show no new outbound dict.cc request (ordering is
    applied after the cache read).
13. Any `/translations` response from `google`, `bing` or `lexin` for
    `stille` has its candidates ordered with each (pos, gender) group contiguous.

## Item — /translations · dictcc_static (locked 2026-12-02)

Local data only — no network needed.

14. `{text:"fyr", from:"nb", to:"de", provider:"dictcc_static", pos:"substantiv"}`:
    the `substantiv`/`m` candidates are exactly the four texts
    `Typ/Kerl [mann]`, `Feuer [brann]`, `Bursche [ung mann]`,
    `Feuerzeug [fyrtøy]` (adjacent, in dump order), each `pos:"substantiv"`, `gender:"m"`; a `Leuchtturm` candidate with `gender:"n"` follows them;
    no `text` contains `{`, `[ugs.]` or `uform.`.
15. `{text:"et fyr", from:"nb", to:"en", provider:"dictcc_static"}`: the
    first candidate is `lighthouse`, `gender:"n"`, and its
    `context` contains `naut.`; `guy` follows.
16. `{text:"rett", from:"nb", to:"en", provider:"dictcc_static", pos:"adjektiv"}`:
    the first candidate has `pos:"adjektiv"` and text `right/straight`;
    a `dish` candidate (`substantiv`, `m`) follows, its `context`
    containing `gastr.`.
17. Pick any `adj adv` row from `providers/dict/no-en.txt` (e.g. `grep -P
    "\tadj adv\t" no-en.txt | head -1`) and query its Norwegian word with
    `pos:"adverb"`: the first candidate has `pos:"adverb"` and contains
    that row's target word; the same query with `pos:"adjektiv"` puts an
    `adjektiv` candidate containing it first.

## Item — /translations · lexin (locked 2026-12-03)

Live LEXIN; `forceRefresh: true` on first call.

18. `{text:"en fyr", from:"nb", to:"nb", provider:"lexin"}`: the first two
    candidates are `en mann, en kar` and `flamme, ild; et brennende materiale`,
    both `pos:"substantiv"`, `gender:"m"`; `en mann, en kar` has `uformelt`
    in its `context`; the third is `et lysende tårn som skal vise vei for
    trafikken (til sjøs)` with `gender:"n"`. No other candidate exists (no
    `brann`, `fyre`, `fyrstikk`, `ildsfarlig`, `antenne`, `påtent`
    definition).
19. Same with `text:"et fyr"`: the first candidate is the `et lysende tårn …`
    definition, `gender:"n"`.
20. `{text:"stille", from:"nb", to:"nb", provider:"lexin", pos:"adjektiv"}`:
    the first two candidates are `uten bevegelse, helt i ro` and `som ikke
    snakker eller gir lyd fra seg, taus; rolig, fredelig`, both
    `pos:"adjektiv"`; then three `pos:"verb"` candidates; none is a
    definition of `framstille`, `stille opp`, `stille inn` or `stille ut`.
    No candidate's `pos` is `verb_no_partisipp`.
21. `{text:"stille ut", from:"nb", to:"nb", provider:"lexin"}`: exactly one
    candidate, `vise for publikum`, `pos:"verb"`.
22. `{text:"ei bok", from:"nb", to:"nb", provider:"lexin"}`: the first
    candidate has `gender:"m/f"`.
23. `{text:"fyr", from:"nb", to:"en", provider:"lexin"}` returns the
    unsupported-pair error (HTTP 4xx, same shape as other unsupported pairs),
    and `GET /providers` still lists `lexin` under `translations`.

## Item — /translations · google, bing, deepl (locked 2026-12-06)

24. `{text:"fyr", from:"nb", to:"en", provider:"google"}` returns exactly
    one candidate; its keys are `text` and `context` only — no `pos`, no
    `gender`, no `sense` — and `context` is `Google Translate`. The same
    holds for `bing` (`Bing Translator`) and `deepl` (`DeepL`).
25. The same request with `pos:"substantiv"` and `gender:"m"` added returns
    a byte-identical body, and neither field appears in the response.

## Item — /tts · type-wide (locked 2026-12-06)

26. `POST /tts {text:"å stille", lang:"nb", provider:"dictcc_api"}` and
    `{text:"stille", …}` return the same candidate list (the base form is
    reduced in smia).
27. `{text:"en bil", lang:"nb", provider:"pygmalion"}` and
    `{text:"bil", …}` likewise.
28. `{text:"husene", lang:"nb", provider:"kaikki"}` returns
    `{provider:"kaikki", candidates: []}` — HTTP 200, no error — and the
    response contains no recording of `hus`.
29. `{text:"rett", lang:"nb", provider:"dictcc_api", pos:"adjektiv"}` is
    accepted (HTTP 200) where it previously rejected the field, and
    `GET /providers` still lists all five `/tts` providers
    (`dictcc_api`, `kaikki`, `pygmalion`, `forvo`, `filmot`).
30. `{text:"hus", lang:"nb", provider:"forvo"}` returns
    `{candidates: [], url: "https://forvo.com/word/hus/#no"}` and
    `{text:"fastsatt av", lang:"nb", provider:"filmot"}` still carries
    `%22` at both ends of the query — unchanged by this change.

## Item — /tts · dictcc_api (locked 2026-12-06)

Live dict.cc; `forceRefresh: true` on the first call of each.

31. `{text:"rett", lang:"nb", provider:"dictcc_api"}` returns **exactly
    one** candidate. It has `source:"human"`, `voice:"mtbboy1993"`,
    `context:"rett"`, `pos` containing all three of `substantiv`,
    `adverb` and `adjektiv`, `gender:["m"]`, and a `sense` string holding
    `riktig`, `direkte` and `domstol` joined with ` / `.
32. No candidate of that response has a `context` of `rett og slett`,
    `å ha rett`, `rett vinkel`, `rett fram`, `rett frem`,
    `å gi rett`, `å snakke rett fra leveren` or `Kunden har alltid rett.`
33. The same request with `pos:"adjektiv"` returns that candidate first
    (it is the only one), and with `pos:"substantiv"` the body is
    identical — the hint removed nothing.
34. `{text:"stille", lang:"nb", provider:"dictcc_api"}` returns exactly one
    candidate, `context:"stille"`, `pos` containing `adjektiv`; no
    candidate has a `context` of `å stille om`, `å stille ut`,
    `Sitt stille!`, `Ti nå stille!` or `å stille et spørsmål`.
35. Running request 34 twice with `forceRefresh: true` both times returns
    the **same** `sha256` both times (the `rec_id → sha256` memo), even
    though dict.cc serves two encodings of that take.
36. `{text:"stille om", lang:"nb", provider:"dictcc_api"}` returns exactly
    one candidate with `context:"å stille om"` — not two candidates with
    two different `sha256` values for the same recording.
37. `GET /tts/{sha256}` for the candidate of 31 returns audio bytes with an
    `audio/*` content type.

## Item — /tts · kaikki (locked 2026-12-06)

38. `{text:"hus", lang:"nb", provider:"kaikki"}` returns **one** candidate
    (not one per PoS row), with no `pos` and no `gender` key at all.
39. `{text:"Hus", lang:"nb", provider:"kaikki"}` returns the same
    candidate as 38.
40. For a word whose kaikki sound item carries dialect `tags` (e.g. `lys`,
    tags `["Fredrikstad","dialectal"]`), the candidate carries
    `voice:"Fredrikstad"`; for a word whose only recording is a
    boilerplate filename (e.g. `abort`), the candidate carries neither
    `voice` nor `context`.
41. `{text:"hus", lang:"nb", provider:"kaikki", pos:"substantiv"}` returns
    a body identical to 38.

## Item — /tts · pygmalion, forvo, filmot (locked 2026-12-06)

42. `{text:"led", lang:"nb", provider:"pygmalion"}` returns the same
    candidates, in the same order, with the same keys as before this
    change (Oslo first, `voice` = dialect, `context` only on a fuzzy
    tier) — the provider is untouched.
43. `{text:"avis", lang:"nb", provider:"pygmalion"}` still carries
    `context:"ei avis"` on its candidates (fuzzy tier 2 intact).
