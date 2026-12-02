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
   the first candidate is `{text:"guy", pos:"substantiv", gender:"m", best:true, …}`;
   a candidate with text `lighthouse` and `gender:"n"` follows; it has no `best`.
2. Same with `text:"et fyr"`: the first candidate's text is `lighthouse`,
   `gender:"n"`, `best:true`.
3. Same with `text:"fyr"`: no candidate's text contains `Fire away`,
   `catch fire` or `a light`. Exactly one candidate has `best:true`.
4. `{text:"stille", from:"nb", to:"en", provider:"dictcc_api", pos:"adjektiv"}`:
   the first candidate has `pos:"adjektiv"` and text exactly
   `quiet/still/silent` (in that order). No candidate's text is
   `to feature`, `to set the clock`, `Sit still!` or `to hover`.
5. Same request with `pos:"verb"`: the first candidate has `pos:"verb"`;
   the `quiet/still/silent` candidate is still present, after it.
6. Same request without `pos`: the same set of candidate texts as in 4/5.
   No candidate's `context` starts with `[` followed by `noun`, `verb`,
   `adj` or `adv`.
7. `{text:"fyr", from:"nb", to:"de", provider:"dictcc_api"}`: the
   `substantiv`/`m` candidate's text is exactly
   `Typ/Kerl [mann] · Feuer [brann] · Bursche [ung mann] · Feuerzeug [fyrtøy]`;
   the strings `{`, `[ugs.]`, `[uform.` and `også fig.` appear nowhere in
   any candidate's `text`; `ugs.` does appear in that candidate's
   `context`.
8. `{text:"å rense", from:"nb", to:"en", provider:"dictcc_api"}`: exactly
   one candidate, `pos:"verb"`, text `to clean/to purify`, `best:true`.
9. `{text:"stille ut", from:"nb", to:"en", provider:"dictcc_api"}`: a
   candidate with text `to feature` is returned.
10. `{text:"bok", from:"nb", to:"de", provider:"dictcc_api"}`: one
    candidate, `pos:"substantiv"`, `gender:"m/f"`, whose text is
    `Buch · Buche [slekt Fagus]` (Buch first by usage); no candidate
    contains `E-Book` or `Psalter`. With `text:"ei bok"` the same
    candidate is `best`.
11. Repeating request 4 with only `pos` changed returns within 300 ms and
    the smia logs show no new outbound dict.cc request (ordering is
    applied after the cache read).
12. Any `/translations` response from `google`, `bing` or `lexin` for
    `stille` has exactly one candidate with `best:true`, the first one.
