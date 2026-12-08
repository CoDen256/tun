# Design — ordbokene-definitions

Settled with the operator on 2026-12-08. Every rule below was decided against
live `ord.uib.no` responses, quoted inline — not against the swagger in
`providers/ordbokene/swagger.yml`, which documents the search endpoint only
and says nothing about article structure.

## The data, as it actually arrives

Two calls, the same pair `adapters/ordbokene_examples.py` already makes:

```
GET /api/articles?w=stille&dict=bm
  → {"meta":{"bm":{"total":6}},"articles":{"bm":[57186,57187,57184,57185,99031,57178]}}
GET /bm/article/57186.json
```

and an article body has this shape (article 57186, `stille` verb, hgno 4):

```
lemmas[0].lemma      = "stille"          → entry
lemmas[0].hgno       = 4                 → dropped (OB5)
paradigm_info[].tags = ["VERB"]          → pos

body.definitions
└── DEF id=4                 no explanations of its own  → a WRAPPER, recurse
    ├── DEF id=2             EXPL "$, $"  → stanse, stagge      ⎫
    │                        EXPL "$"     → tilfredsstille      ⎬ candidate 1
    │                        EX   "$ sulten"                    ⎭
    ├── DEF id=3             EXPL "$, $"  → dempe, lindre       ⎫ candidate 2
    │                        EX   "tablettene $ de …"           ⎭
    └── DEF id=1             EXPL "$"     → stemme              ⎫
                             EX   "det ble sagt at hun …"       ⎬ candidate 3
                             SUB  "stille seg"                  ⎭ (dropped, OB7)
```

which is, verbatim, the three readings the ordbokene web page numbers 1., 2.,
3. and the operator asked for.

Not every article has the wrapper. `fyr¹` (18543) and `stille` the noun
(99031) put their explanations directly under `body.definitions[0]`. And
`stille` the adjective (57185) nests a third level: `DEF id=2` has
`sub_definition: true` children. One rule covers all three — see OB1.

## OB1 — a candidate is a definition node that speaks for itself

> A `definition` node with at least one explanation of its own is a
> candidate. A node with none is recursed into.

This is the whole traversal. It is not "take the second level", which would
be wrong for the flat articles, and not "take the leaves", which would be
wrong for `stille` verb `DEF id=2` (it has explanations *and* a sub-article).

The `sub_definition: true` children self-eliminate rather than needing a
special case. Live, every one observed carries a single explanation of the
form `brukt som adverb:` / `brukt som adjektiv:` — which `/examples`' O3 rule
already classifies as a PoS-switch note rather than sense text. Strip it and
the node has no explanations left, so OB1 does not emit it.

Rejected: emitting sub-definitions as candidates with their parent's text.
They would be duplicates carrying a different `pos`, and `/definitions` has no
field in which to say "this is the adverbial use of the sense above".

Accepted consequence, recorded rather than fixed: the adverbial reading of
`stille` is therefore absent from `/definitions`. It is present in
`/examples`, which is where its evidence (the example sentences) lives.

## OB2 — the definition text

A node's explanations, each resolved, joined `; `, whitespace collapsed.

`$` placeholders are filled in order from the explanation's own `items[]`, the
rule `/examples` O2 already implements:

| item `type_` | resolves to |
|---|---|
| `article_ref` | `lemmas[-1].lemma` — **the lemma alone** |
| `entity` | its `concepts.json` expansion (OB4) |
| anything with `text` | that text |

A count mismatch between placeholders and items drops **that explanation**,
not the candidate — a weaker failure than `/examples` O4's, which drops the
example. If every explanation of a node is dropped this way the node yields no
candidate, which is OB1 applied to what survived.

**The parentheses the operator asked to ignore are never constructed.** The
web page renders `stanse (2II, 2)` by reading `article_ref.lemmas[].hgno` and
`article_ref.definition_order`; both are separate JSON fields that this
adapter simply does not read. There is no stripping step to get wrong.

Worked, live:

```
DEF id=2   EXPL "$, $"  items=[ref stanse(hgno 2, order 2), ref stagge(order 2)]
           EXPL "$"     items=[ref tilfredsstille]
  →  definition: "stanse, stagge; tilfredsstille"
DEF id=3   →  "dempe, lindre"
DEF id=1   →  "stemme"
```

## OB3 — cross-reference-only definitions are kept

`/examples` drops an explanation that resolves to a bare `$`. That rule exists
because an *unresolvable* placeholder would otherwise be emitted literally.
Here the placeholder resolves, and what it resolves to is the definition.

`fyr²` (18544) is three such nodes and nothing else:

```
DEF id=2  EXPL "$" → article_ref ild            →  definition: "ild"
DEF id=5  EXPL "$" → article_ref fyrrom         →  definition: "fyrrom"
DEF id=6  EXPL "$" → article_ref fyringsanlegg  →  definition: "fyringsanlegg"
```

Drop them and the word `fyr` loses the entire "fire" reading. They are kept.
An explanation that resolves to a bare `$` because nothing resolvable was
there is still dropped — that is OB2's mismatch rule, unchanged.

## OB4 — labels come from ordbokene's own taxonomy

`GET /bm/concepts.json` → `{"id":…,"name":…,"concepts":{<id>:{"class":…,"expansion":…}}}`,
424 entries. The `class` field does the work:

```
 domain   (57)  fys="i fysikk"  i_anat="i anatomi"  bot="botanikk"      → LABEL
 rhetoric  (9)  overf="i overført betydning"  neds="nedsettende"        → LABEL
 relation (28)  el="eller"  jf="jamfør"  mots="motsatt"                 → inline
 grammar  (57)  adv="adverb"  subj="subjekt"                            → inline (O3 territory)
 null     (57)  saerl="særlig"  e_l="eller lignende"                    → inline
 language(206)  lat.  gr.                                               → etymology only
```

`domain` and `rhetoric` **are** the two things dict.cc puts in its bracket
(subject tags) and the one thing LEXIN puts there (the `kom` register note).
That correspondence is why no judgment call is needed here and no
hand-maintained list is introduced — which matters, because
`ordbokene_examples.py`'s hand-written 12-entry list is exactly what this
change is also fixing.

The label text is ordbokene's **expansion verbatim** — `i overført betydning`,
not `overført`. The spec requires labels "each set in the provider's own
order"; rewriting the wording would be the same category of invention as
re-deriving the abbreviation list.

A label is also read from an explanation's leading `… :` prefix. Measured over
373 explanations across 25 words: 34 carry a colon, and all 34 were label
prefixes — `om farge`, `om lyd`, `om svar`, `i spill`, `i typografi`,
`om eldre skrifter`, `med person eller vesen som subjekt`, plus 8 `brukt som …`
that O3 removes first.

```
"i medisin: svikt i evnen til å holde på urin og avføring"
 └─ label ─┘ └────────────── definition ──────────────────┘
```

The split happens **after** `$` resolution — 12 of the 34 prefixes are
themselves a placeholder (`"$: strøm av $ stråling som et menneskeøye kan
registrere"`), so splitting first would cut the wrong string.

**Narrowed when built (2026-12-08).** The two sources above turned out to be
one. Across 30 words, every `domain`/`rhetoric` abbreviation appearing in a
definition — 19 of them — is already colon-terminated:

```
 [lys]  '$: strøm av $ stråling som et menneskeøye kan registrere'   fys   → i fysikk
 [rot]  '$: tall i forhold til et annet tall som blir likt …'        i_mat → i matematikk
 [nøkkel] 'i $: tegn som settes først på et linjesystem …'           mus   → musikk
 [land] '$: komme i normal sinnstilstand etter en sterk opplevelse'  overf → i overført betydning
```

So the colon rule already lifts them, and a second branch routing on `class`
would have been dead code. The concepts table still does the work that
matters — it supplies the *expansion* that the colon rule then splits on —
but it is not consulted for which text is a label. An abbreviation that is
NOT colon-terminated stays inline, which is the right answer anyway: `i
fysikk` in the middle of a sentence is not a label.

Residual risk, recorded and accepted: an explanation whose definition text
legitimately contains a colon would lose its head to the bracket. None was
observed. A length guard was considered and rejected — it would be a
threshold with no evidence behind it, and the failure it guards against costs
a label's position, never a candidate (the tier-2 judgment
`definitions-split` DF5 already took for dict.cc's labels).

## OB5 — the article, and what is dropped

`senses` is at most one member, `[labels] {article}`, per
`definitions-split` DF5's notation.

The article is read from the paradigm tags, not guessed from the inflection
class:

```
 ["NOUN","Masc"]                       → {en}       fyr¹, fyr², inkontinens
 ["NOUN","Neuter"]                     → {et}       fyr³, stille (noun)
 ["NOUN","Fem"]  +  ["NOUN","Masc"]    → {en/ei}    bok, stille (noun, hgno 1)
```

A lemma with two paradigms of the same gender (`fyr³` has two `Neuter`) yields
one article, deduplicated. A non-noun yields none, and if there is also no
label the candidate has no `senses` key at all — never `[]`.

**`hgno` is dropped.** It is a homograph index: bookkeeping that tells a
reader nothing, the same category as LEXIN's `hom-N`/`pol-N`, which
`lexin_definitions.py` already drops via `_INDEX_NOTE_RE`. The readings stay
distinguishable without it — by their definition text, and for `fyr` by the
article (`{en}` vs `{et}`).

## OB6 — exact headword, which costs something real

The `lexin` LX2 rule, applied unchanged: compare `provider_headword` of
ordbokene's lemma against `provider_headword(parse_query(query).base)`.

ordbokene resolves inflection server-side, which is a feature for `/examples`
and a liability here:

```
 w=fyr     → fyr¹  fyr²  fyr³  |  fyre    (fyr is the imperative of fyre)
 w=stille  → stille ×5         |  still   (the adjective)
 w=stilte  → stille(v) ×2      |  stilt   — all three dropped: no exact lemma
```

The operator chose to follow the dict.cc/lexin convention (2026-12-08). The
accepted cost is that ordbokene answers nothing for an inflected query even
though upstream would — which is consistent, since `/definitions` takes a
citation form by contract, and `norwegian-input` is where form handling lives.

All homographs survive: each `fyr¹ fyr² fyr³` lemma is literally `fyr`.

Rejected: matching against the paradigm's `word_form` list. It would make
ordbokene the only provider answering `stilte`, at the price of dragging
`fyre` into a lookup of `fyr` — a different word, with a different `pos`,
that would take a whole `pos` block in the ordering.

## OB7 — sub-articles are not candidates

`ta fyr`, `i fyr og flamme`, `gi fyr`, `stille seg` are `sub_article` nodes
nested inside a definition. Each is a real dictionary entry with a real
definition — and each is a **superset** of the headword, which DF6 forbids on
this kind in as many words: *"The translation of a longer phrase is not a
translation of the word inside it."* `stille` must not answer `stille opp`
whether the superset comes from dict.cc or from ordbokene.

They are already served: `/examples` O5 emits each as an `expression`
candidate, which is the shape that can carry them.

## OB8 — nothing new in the ordering layer

Because the adapter emits a scalar `pos` and an `{article}` inside `senses`,
every ordering rule `definitions-split` DF9 specified applies as written:

```
POST /definitions {query:"et fyr", lang_from:"nb", lang_to:"nb", provider:"ordbokene"}

  provider  "ordbokene"
  headword  "fyr"
  candidates
    {entry:"fyr", definition:"anlegg til å sende ut lys …", pos:"substantiv", senses:["{et}"]}   ← et
    {entry:"fyr", definition:"mann, kar",                   pos:"substantiv", senses:["{en}"]}
    {entry:"fyr", definition:"ild",                         pos:"substantiv", senses:["{en}"]}
    {entry:"fyr", definition:"fyrrom",                      pos:"substantiv", senses:["{en}"]}
    {entry:"fyr", definition:"fyringsanlegg",               pos:"substantiv", senses:["{en}"]}
```

The adapter's own job is only to return `pos` blocks already contiguous —
`make_definition_blocks_contiguous`, as `lexin_definitions.py` does on its way
out. Article ordering, the `pos` hint, and key order are the orderer's.

## OB9 — the shared module, and the `/examples` defect

`ordbokene_examples.py` currently owns the article fetch, `$` resolution,
`_article_pos`, the `_PARADIGM_POS` map and `_POS_SWITCH_RE`. The definitions
adapter needs all five. They move to a shared `adapters/_ordbokene.py`; both
adapters import from it. Whether the gender derivation lives there too is the
builder's call (tier 2) — only the definitions adapter uses it today.

The move carries one behaviour change, which is a fix:

```
  _ENTITIES = {"adv": "adverb", "subst": "substantiv", … 12 entries}
  texts.append(_ENTITIES.get(item["id"], item["id"] or ""))
                                         └──────────────┘ raw id on a miss
```

Those 12 ids are all `class: "grammar"`. Live, `/examples` therefore emits
`t_forsk_f`, `e_l`, `f_eks` and `sms_er` as literal strings inside `sense`
text. `concepts.json` has correct expansions for all of them. The fallback to
the raw id stays for an id genuinely absent from the fetched table — a visible
gap is still better than a guess, and it is what keeps a concepts fetch
failure from emptying every sense.

The concepts table is fetched once and held for the process lifetime: it is a
424-row reference list that changes on ordbokene's release cycle, not per
lookup. A failed fetch degrades to the raw-id fallback rather than failing the
lookup — the `serves before it migrates` instinct (D157) applied to a
reference table.

## OB10 — cost

N+1 upstream requests per lookup: one search, one per matching article
(`stille` → 6, `fyr` → 4), plus the once-per-process concepts fetch. Identical
to what `/examples` already does against the same host, and absorbed by the
lookup cache, which keys on `(kind, provider, sha256(input))`. The `pos` hint
is applied after the cache read, so changing it never re-issues the six calls.
