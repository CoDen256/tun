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

## DA2: ordbokene "brukt som" in every spelling; relation placeholders

> ordbokene "brukt som" displayed falsly, i think it should be as a separate
> expression, or example + pos, but it just says "brukt som"

### What was observed (live, 2026-12-14)

SE7 handles only `brukt som <pos>:` followed by examples. ordbokene writes the
same note several other ways (a survey of 10 words):

| spelling | words | result today |
|---|---|---|
| `brukt som adverb` (no colon) | `fast`, `høy` | the note becomes `definition.nb` |
| `brukt som adverb;` | `god` | the note becomes `definition.nb` |
| `brukt som adverb: i høy grad` (own text) | `god`, `helt`, `rett`, `bra` (`gradsadverb: temmelig`) | label "brukt som adverb" on an item left in the **adjective** candidate |
| `brukt som adv: svært, riktig` (abbreviated) | `rett` | same as above |
| `brukt som sarkastisk kommentar` | `vel` | correct: this is a real definition, not a PoS switch |

Side bug, found in the same adapter: ordbokene writes `motsi $ spotte en
autoritet $ noe hellig` with two `relation` items (`el`). smia resolves those
to an empty string, so `banne i kirken` reads "motsi spotte en autoritet noe
hellig".

### Decisions

1. **Example + PoS, every spelling.** The operator chose this over "separate
   expression". Any explanation starting `brukt som <pos>` / `brukt <pos>`
   whose `<pos>` maps to the canonical vocabulary is a PoS switch, whether a
   colon, a semicolon or nothing follows it. `gradsadverb` maps to `adverb`.
   Whether other compounds map is the builder's tier-2 call.
2. **Which definition.** If the note has text of its own after it
   (`i høy grad`, `temmelig`, `fullt ut, fullstendig, aldeles`), that text is
   the item's definition. Otherwise the item borrows the enclosing node's
   definition, as SE7 already does. Either way the item holds the sub-node's
   examples and sits in the candidate of the named PoS.
3. **The note itself is never output.** Not in `definition`, not in `labels`.
4. **Non-PoS "brukt som …"** stays an ordinary explanation.
5. **Relation placeholders** (`el` → `eller`) expand through ordbokene's
   published concepts table (`class: relation`), the same way an abbreviation
   (`entity`) already does. The operator included this side bug in the
   package.

## DA3: dict.cc gloss vs label

> dictcc "svær" classifies ungewöhnlich "uvanlig" as label not as sense + "et
> syn" label but should be sense "evne til å se"

### What was observed

- `svær` → `ungewöhnlich [uvanlig]`: `uvanlig` is on the hard-coded context
  word list, because dict.cc also writes `[uvanlig]` to mean "rarely used".
- `et syn` → `Sehkraft [evne til å se]`: four words, and the gloss rule allowed
  at most three.

### Decisions

1. `uvanlig` leaves the context-word list. A `[uvanlig]` bracket is a gloss
   wherever it appears, including the places where dict.cc meant "rarely
   used". The operator accepted that trade.
2. A gloss part may be **one to five words** (was three). Every other gloss
   rule stays as it is. Object and complement brackets (`[et spørsmål]`,
   `[for å bli henrettet]`) remain labels through the opener rule.
3. Glosses already apply to `/expressions` too, so the same change reaches
   both kinds.

## DA4: dict.cc `<…>` marks

> et gull dict cc two identical audios even though two different speakers

### What was observed

dict.cc writes the entry as `gull <Au>`. smia strips `{…}` and `[…]` but not
`<…>`, which is dict.cc's abbreviation/symbol mark. As a result:

- neither `gull` recording is an exact match, so both are returned as
  supersets with `audio: true`, no hash, and transcript `gull <Au>`;
- stabbur resolves a superset by asking `/tts` for its transcript and taking
  the first hit (`stabbur/ui/ui.js` around line 1983), so both speakers play
  the same recording;
- dict.cc `/definitions` for `gull` is empty, and `gull <Au>` appears as an
  `/expressions` candidate of `gull`.

### Decisions

1. `<…>` is an annotation group on every dict.cc kind: `/definitions`,
   `/expressions` and `/tts`. It is removed before matching and from every
   emitted text (`entry`, `expression`, values, `transcript`).
2. Its content is kept as a **label**: in the item's `labels` on
   `/definitions` and `/expressions`, and on `/tts` among the candidate's
   `senses` brackets.
3. The stabbur-side weakness (equal transcripts from different speakers
   resolve to the first hit) is **not** in this smia-only package. The
   operator placed it in a new package of the same batch, `stabbur superset
   audio resolution`.

## DA5: no German gender marks

> german remove gender in {}

### What was observed

This could not be reproduced on 2026-12-14. Current smia output for `fyr`,
`mann`, `syn`, `hus`, `bok`, `stille` and `gutt` (dict.cc API and dump,
definitions and expressions) contains no `{m}`/`{f}`/`{n}`, and no dev
stabbur note's senses do either. The operator's rule is general all the same:
"i don't need the german genders next to the word, drop them completely.
`Typ {m}` is always just `Typ`." One path can still leak one: a `{…}` nested
inside a `[…]` bracket (`[Kerl {m}, Bursche {m}]`) is captured whole, fails
the gloss test because of the `{`, and lands in `labels`.

### Decisions

1. smia guarantees that no dict.cc `/definitions` or `/expressions` output, in
   any language, values, labels, entry or expression, contains a `{…}` group.
   Nested marks are stripped before the gloss test. The source side's own
   `{…}` remains the candidate's `gender`, as before.
2. Stored data is **not** this change's concern: smia is stateless. The
   operator asked for a one-time cleanup of stored stabbur senses as a
   separate package of this batch, `stabbur stored gender-mark cleanup`.
