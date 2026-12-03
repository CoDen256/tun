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
