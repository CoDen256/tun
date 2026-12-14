# Design

Design decisions of the `smia dictionary adapter fixes` package, one section
per locked backlog item. The operator's verbatim backlog wording is quoted
first. Everything below the quote was settled with the operator in the
`/tun-design` session on 2026-12-14.

## DA1: dict.cc preposition + object is a sense with a complement

> dictionary cc, prepositions + noe/noen is a sense with complement, not
> expression, + plain noe/noen without preposition
>
> ordboka classifies banne på as Partikel not preposition

### What was observed (live, 2026-12-14)

- `dictcc_api` `/expressions` for `banne` returns `å banne over noen/noe`
  (`jdn./etw. verfluchen`) as a stand-alone expression. `/definitions` for
  `banne` holds only `fluchen`.
- The same shape is everywhere: `å komme på noe`, `å holde med noen`,
  `å ta på noen/noe`, `å gå gjennom noe`, `å ta imot noe` / `å ta imot noen`.
- `ordbokene` files `banne på` as a sub-article tagged `EXPR`, with no
  preposition or object mark. Its `/definitions` answer for `banne på` also
  carries `labels: ["Se"]` and `definition.nb: "være sikker på; banne"`,
  because the "Se: $" cross-reference explanation is only dropped on the
  `/expressions` path.

### Decisions

1. **The rule (dict.cc only).** The operator's position: dict.cc always writes
   an object slot after a preposition. A source term that, cleaned as for the
   exact-headword match, reads `<headword> <tail>` is a **sense of the
   headword** when `<tail>` is
   - `OBJ` (the plain transitive form, `å stille noe`), or
   - `P OBJ`, where `P` is one word that is **not** an adverb-only particle,

   and `OBJ` ∈ {`noe`, `noen`, `noe/noen`, `noen/noe`}.
   It joins the `/definitions` candidate of `(headword, pos, gender)` like any
   exact row. Its item carries `complement: <tail>` exactly as dict.cc writes
   it (`over noen/noe`, `noe`). The object slot is kept in the complement, as
   the operator ruled.
2. **Adverb-only particles mark a different verb.** When `P` is an adverb-only
   particle, the term is a particle verb, not a use of the headword, and stays
   an `/expressions` candidate of the headword (`å stille opp noe` under
   `stille`). When the query is itself the particle verb (`stille opp`), the
   same term reads `<stille opp> noe` and is a sense of it with
   `complement: "noe"`. No special case is needed. The rule simply runs
   against whatever the headword is.
   The particle list is the builder's: closed, hand-written, extendable. The
   floor is `opp, ned, fram, frem, inn, ut, igjen, bort, tilbake, hjem, unna,
   sammen, vekk, løs, fast`. A word that can be either particle or
   preposition (`av`, `på`, `over`, `i`, `med`, `til`, `om`, …) counts as a
   **preposition**. A wrong call moves an entry between a sense and an
   expression and never drops it.
3. **Nothing longer qualifies.** `å stille noe til rådighet`,
   `å stille seg tvilende til noe` and `å stille noen opp mot veggen` stay
   expressions. Only the two tail shapes above count.
4. **Removed from `/expressions`.** A term that DA1.1 makes a sense of the
   query is no longer an `/expressions` candidate of that query, so it never
   appears in both places.
5. **`noe`/`noen` merge.** Within one candidate, items whose complements differ
   only in the object slot (`over noe`, `over noen`, `over noe/noen`) and that
   share a definition value merge, by the existing rule (same language,
   case-insensitive, transitive). The merged complement keeps the shared part
   and writes the slot `noe/noen`. Items whose prepositions differ never
   merge.
6. **ordbokene stays as it is.** ordbokene does not mark preposition vs
   particle, and the operator accepts that as ordbokene's limitation:
   `banne på` remains an ordbokene `/expressions` candidate.
7. **ordbokene "Se:" on `/definitions`.** An explanation reading "Se: …" is
   navigation and is dropped on `/definitions` too, exactly as on
   `/expressions`. A label `Se` and a trailing cross-referenced lemma no
   longer appear.

### Why the complement now comes from dict.cc

`definitions-api` allows a complement only "from a structural mark in its
source". dict.cc's `noe`/`noen` slot after the headword **is** such a mark: it
is part of the entry's term, not inferred from example text. This decision
widens the requirement's examples and leaves its principle unchanged.

### Cache

dict.cc and ordbokene `/definitions` and `/expressions` answers already in
`lookup_cache` describe the old shape. They must not be served after deploy.
How they are invalidated is the builder's call (tier 2). The deploy step goes
in `OPERATOR-CHECKLIST.md`.
