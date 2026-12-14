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
