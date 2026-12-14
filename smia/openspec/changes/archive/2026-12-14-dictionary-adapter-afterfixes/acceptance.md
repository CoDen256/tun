# Acceptance criteria

The operator waived in-browser testing for this package. Each criterion is
checked against the rebuilt dev smia (`POST` on the try-it console or the
adapter's live answer) by an agent that did not write the code.

1. `/expressions {query:"ta", provider:"dictcc_static"}`: candidate `å ta opp`
   holds `{complement:"noe"}` with `de` `etw. aufnehmen` and
   `{complement:"noe (med noen)"}` with `nb` `bringe frem noe til drøfting`,
   `de` `etw. (jdm. gegenüber) ansprechen/thematisieren`. No candidate reads
   `å ta opp noe` or `å ta opp noe (med noen)`.
2. Same call: `å ta igjen` holds an item with complement `noen`; `å ta seg`
   holds an item with complement `av noe`. *(Corrected at build: dict.cc's
   only object entry is `å ta igjen noen`, and the tail is kept as written.)*
3. `/expressions {query:"stille", provider:"dictcc_api"}`:
   `å stille noe til rådighet` is listed unchanged; `å stille opp` holds an
   item with complement `noe` (`etw. aufstellen`).
4. `/definitions {query:"ta opp", provider:"dictcc_static"}`: items with
   complement `noe` and `noe (med noen)` as in 1.
5. `/definitions {query:"banne", provider:"dictcc_api"}` still holds
   `over noen/noe`; `/definitions {query:"ta"}` still holds `på noen/noe`,
   `av noe`, and nothing starting `opp`/`ned`.
6. No dict.cc `/definitions` or `/expressions` answer for `stille`, `ta`,
   `stille opp`, `banne` carries a label `Akk.`, `Dat.`, `Gen.`, `Nom.` or a
   `+`-form of them; `in einer Schlange` (`å stille seg i kø`) is still a label.
7. A Norwegian-side bracket longer than five words appears as `definition.nb`,
   not a label (e.g. in `/definitions` or `/expressions` for a word whose
   dump row carries one; the builder names the word it used).
