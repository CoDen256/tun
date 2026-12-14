# Acceptance criteria — smia-pure-client

The review contract for the build phase. Every criterion is an observable
end state in the running stabbur UI (dev compose, claude-in-chrome),
backed by smia built from `provider-contract-unify` — never by reading
code. An agent that did not write the code verifies these.

Dev setup: root stack (or `stabbur` + `smia`) up, outbound network for
dict.cc; in Settings, target languages `en` and `de`, with `dictcc_api`
first in both languages' translation order.

---

## Item — translations (locked 2026-12-02)

1. Create a word note `fyr`, part of speech `substantiv`, inflections
   article `en`, no translations. Run Prefill. The Translations field then
   holds exactly: one `en` row `guy`, and four `de` rows in this order —
   `Typ/Kerl [mann]`, `Feuer [brann]`, `Bursche [ung mann]`,
   `Feuerzeug [fyrtøy]`. No row reads `lighthouse` or `Leuchtturm`.
2. Change that note's article to `et`, clear its translations, run Prefill:
   the `en` row is `lighthouse` and the single `de` row is `Leuchtturm`.
3. Open the translations Suggest sheet on the note from (1): the dict.cc
   box lists, under `de`, five rows; `Typ/Kerl [mann]` is ONE row (no
   chevron, no separate `Typ` or `Kerl` row). Its badge reads the noun
   abbreviation followed by `m`; the `Leuchtturm` row's badge ends in `n`.
4. No row anywhere in the sheet shows a "best" label or a star.
5. On a note `stille` (adjektiv) with no translations, the dict.cc `en`
   section shows `quiet/still/silent` as one row; clicking its Use adds
   exactly one `en` translation row reading `quiet/still/silent`.
6. Clicking Use on `Feuer [brann]` when the note already has
   `Typ/Kerl [mann]` adds a new `de` row `Feuer [brann]`; the existing row
   still reads exactly `Typ/Kerl [mann]`; the `Feuer [brann]` sheet row
   then shows as used.
7. Running Prefill again on the note from (1) adds no duplicate rows.
8. In the browser's network panel, the `/api/enrich/translations` request
   bodies from (1) carry `pos: "substantiv"` and `gender: "m"`.
9. With the note's part of speech set to `verb`, the `stille` sheet's
   dict.cc `en` section lists `to ask [et spørsmål]` first and its badge is
   highlighted as matching; `quiet/still/silent` is still listed below it.
