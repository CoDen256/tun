# Design

Operator decisions, 2026-12-14, verbatim intent in each heading's note.

## AF1: German case labels

> also ignore Dat. Akk. Gen. labels in german that have declinations

A label made only of case markers (`Nom.`, `Akk.`, `Dat.`, `Gen.`, with or
without `+`) and connecting words (`auch`, `oder`, `od.`, `meist`, `selten`,
`ugs.`, `veraltet`, `pl.`, `im Pl. mit`, punctuation) is dropped, on every
dict.cc kind. Survey of the dump: `Akk.` 26 024, `Dat.` 7 350, `+Gen.` 539,
`+Dat.` 526, `Gen.` 465, `+Akk.` 225, `Nom.` 92, plus combinations such as
`Gen., ugs. auch Dat.`. A label with any other content stays whole.

## AF2: the object slot of an expression is its complement

> ta opp noe is correctly an expression, but the definition it has, should
> include noe as complement and ignore it in the expression field, also
> å ta opp noe (med noen) … should return two definitions … same goes for
> "ta igjen noe", complement should be "noe" and ta seg av noe, complement
> is "av noe"

- A dict.cc expression term ending in a complement tail (`OBJ`, or
  `P OBJ` with `P` a preposition, optionally followed by one parenthesised
  group) loses the tail from `expression`; the tail becomes the item's
  `complement`. Only when something besides the headword remains (otherwise
  it is DA1's sense of the headword, not an expression).
- Entries with the same stripped expression are one candidate, one item per
  distinct complement plus the uncomplemented entries' item. The noe/noen
  merge of DA1.5 applies between them.
- Examples: `å ta opp` → `{complement:"noe", de:"etw. aufnehmen"}` and
  `{complement:"noe (med noen)", nb:"bringe frem noe til drøfting",
  de:"etw. (jdm. gegenüber) ansprechen/thematisieren"}`; `å ta igjen` →
  `noe`; `å ta seg` → `av noe`.
- An object not at the end (`å stille noe til rådighet`) leaves the term as
  it is.
- The parenthesised extension also counts on `/definitions`: query
  `ta opp` gets both items above.

## AF3: no gloss word cap

> remove the 5 cap on words in the labels completely, if there is nothing
> that it will mess with

Surveyed the whole NO-DE/NO-EN dump: without a cap, 146 bracket kinds (160
rows) move from label to definition, and every one sampled is an explanation
(`person som leder husholdningen ved et hoff eller i et herskapelig hus`,
`space probe designed to orbit a celestial body`). Nothing breaks: the
opener, capitalisation, character and context-word rules still keep objects
and categories as labels. Cap removed.

## AF4: detect prepositions, not adverbs

> the amount of adverbs is infinite that you can use as expression, but the
> amount of prepositions is not, so we have to rely on detecting
> prepositions in the complements, and the rest is always expression

Correct, and adopted: `P` must be in a closed preposition list (the
builder's, extendable; floor: av, bak, blant, etter, for, foran, forbi, fra,
før, gjennom, hos, i, ifølge, imellom, imot, innen, innenfor, istedenfor,
langs, med, mellom, mot, nedenfor, om, ovenfor, over, overfor, på, rundt,
siden, til, under, uten, utenfor, ved, via, bortover, nedover, oppover,
innover, utover). Words that are both preposition and particle
(på, av, over, om, til, med, i) count as prepositions, as in DA1; `opp`,
`ned`, `inn`, `ut`, `fram`, `frem`, `igjen`, `bort` are not on the list even
where grammar would allow a prepositional reading (`opp bakken`), so
`ta opp noe` stays an expression as the operator ruled. Replaces DA1.2's
adverb-only exclusion list.

## Cache

Another scoped purge of dict.cc `/definitions` + `/expressions` (and dict.cc
`/tts` only if its `senses` output changes) — same mechanism as
`a7d3c5e9f2b4`.
