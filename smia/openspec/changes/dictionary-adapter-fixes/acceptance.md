# Acceptance criteria

The review contract for `/tun-build`. Every criterion is checked in the dev
compose stack: the smia try-it console at `/smia/` and stabbur's note editor
at `/stabbur/`, through claude-in-chrome. A criterion passes only when the
described end state is actually seen on screen.

## DA1: dict.cc complement senses; ordbokene "Se:" leak

1. In the smia try-it console, `POST /definitions {query:"banne", provider:"dictcc_api"}`
   shows a `verb` candidate with two items: one `fluchen`, and one with
   `complement: "over noen/noe"` and `definition.de` `jdn./etw. verfluchen/über jdn./etw. fluchen`.
2. The same console, `POST /expressions {query:"banne", provider:"dictcc_api"}`:
   no candidate reads `å banne over noen/noe`. `Det kan du banne på!` is still listed.
3. `POST /definitions {query:"ta", provider:"dictcc_api"}` shows items with
   complements `på noen/noe` (`jdn./etw. anfassen`), `av noe`
   (`etw. ausziehen`: `av` counts as a preposition) and `imot noe` /
   `imot noen`. The two `imot` complements appear as two items because their
   `de` values (`etw. entgegennehmen`, `jdn. aufnehmen`) share nothing. No
   item's complement starts with `opp` or `ned`.
4. `POST /expressions {query:"stille", provider:"dictcc_api"}` still lists
   `å stille opp noe`, `å stille noe til rådighet` and
   `å stille seg tvilende til noe`.
5. `POST /definitions {query:"stille opp", provider:"dictcc_api"}` shows an
   item with `complement: "noe"` and `definition.de` `etw. aufstellen`.
6. `POST /definitions {query:"banne på", provider:"ordbokene"}` shows exactly
   one item, `definition.nb` `være sikker på` with the example
   `det kan du banne på`, with **no** `labels` and no `; banne` in the text.
   `POST /expressions {query:"banne", provider:"ordbokene"}` still lists
   `banne på`.
7. In stabbur, on a word note `å banne`, opening the definitions suggestion
   sheet with provider dict.cc shows the `over noen/noe` sense as its own
   suggestion, with its complement visible. Taking it adds a sense whose
   complement is `over noen/noe`. The expressions sheet for the same note,
   provider dict.cc, does not offer `å banne over noen/noe`.
8. Repeating criterion 1 a second time (served from cache) gives the identical
   answer. A dict.cc `/definitions` answer for `banne` that was cached before
   deploy is not served: the dev cache is seeded first by running the old
   code once.

## DA2: ordbokene "brukt som"; relation placeholders

9. smia try-it console, `POST /definitions {query:"fast", provider:"ordbokene"}`:
   an `adverb` candidate holds an item `som ikke kan flyttes` with the example
   `det står fast`. Searching the result for `brukt som` (browser find) finds
   nothing.
10. `POST /definitions {query:"god", provider:"ordbokene"}`: an `adverb`
    candidate holds `i høy grad` (example `da han hørte det, ble han godt
    forbannet`) and `vel; gjerne`. Neither item appears in the `adjektiv`
    candidate. No `labels` and no text contain `brukt som`.
11. `POST /definitions {query:"hel", provider:"ordbokene"}`: an `adverb`
    candidate holds `fullt ut, fullstendig, aldeles`. A `substantiv` candidate
    exists for the `brukt som substantiv:` node. Nothing contains `brukt som`.
    *(Corrected at build: the design session named `helt`, but the note sits
    in the `hel` article, which OB6's exact-headword rule keeps out of a
    `helt` query.)*
12. `POST /expressions {query:"vel", provider:"ordbokene"}` still shows, under
    `vel bekomme`, an item whose text is `brukt som sarkastisk kommentar`.
    *(Corrected at build: ordbokene files it under that sub-article, not on
    `/definitions`.)*
13. `POST /expressions {query:"banne", provider:"ordbokene"}`: `banne i kirken`
    reads `motsi/spotte en autoritet/noe hellig` (no spaces around
    either `/`).
14. In stabbur, a word note `god` → definitions sheet, provider ordbokene:
    the adverb group lists `i høy grad`, and no suggestion on the sheet shows
    the text "brukt som adverb".

## DA3: dict.cc gloss rule

15. smia try-it console, `POST /definitions {query:"svær", provider:"dictcc_api"}`:
    an item shows `definition.nb` `uvanlig` with `definition.de`
    `ungewöhnlich`. No item has `uvanlig` in `labels`.
16. `POST /definitions {query:"et syn", provider:"dictcc_api"}`: an item shows
    `definition.nb` `evne til å se` with `Sehkraft` in `definition.de`. No item
    has `evne til å se` in `labels`.
17. `POST /expressions {query:"stille", provider:"dictcc_api"}`:
    `å stille noen opp mot veggen` still carries `for å bli henrettet` as a
    label, not as a definition.
18. In stabbur, a word note `svær` → definitions sheet, provider dict.cc, lists
    a suggestion whose Norwegian definition is `uvanlig`.

## DA4: dict.cc `<…>` marks

19. smia try-it console, `POST /definitions {query:"gull", provider:"dictcc_api"}`:
    a `substantiv` candidate `gull` (gender `et`) shows `gold` / `Gold` with the
    label `Au`. No text in the result contains `<`.
20. `POST /expressions {query:"gull", provider:"dictcc_api"}` lists no
    candidate `gull <Au>`. The proverbs (`Morgenstund har gull i munn.` and so
    on) are still listed.
21. `POST /tts {query:"et gull", provider:"dictcc_api"}`: two candidates with
    transcript `gull` (voices `DasNi23` and `mtbboy1993`), each with its own
    inline player. Playing both gives two audibly different recordings, and the
    two `sha256` values in the result differ.
22. In stabbur, a word note `et gull` → audio sheet, provider dict.cc: two
    speaker rows for `gull`. Taking each one in turn stores a different audio
    blob, so the note's audio hash changes between the two takes.

## DA5: no gender marks

23. smia try-it console, `POST /definitions` and `POST /expressions` with
    provider `dictcc_api`, then again with `dictcc_static`, for `fyr`, `mann`,
    `gutt`, `bok` and `hus`: browser find for `{` matches nothing in any
    result body.
24. `POST /definitions {query:"en fyr", provider:"dictcc_api"}` shows the
    German `Typ` (merged as `Typ/Kerl/Bursche`), never `Typ {m}`, and the
    candidate still carries `gender: "en"`.
