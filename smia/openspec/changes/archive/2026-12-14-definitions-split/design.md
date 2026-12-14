# Design — definitions-split

Settled with the operator on 2026-12-08, batch `shadow-smia-pronunciation`,
package *smia afterfixes /translations*. Every rule below was decided against
live data (the dev `dictcc_static_entry` dump and live
`translate.googleapis.com` probes), quoted inline.

## DF1 — two kinds, not one endpoint with a mode

The backlog asks *"maybe additional endpoint for machine translation vs
/dictionary lookup?"*. Two kinds, not a `mode` field and not a role on the
catalog.

A kind in this service is named for **what the answer is** — that is why
`tts-afterfixes` moved forvo and filmot to `/links` rather than flagging them
inside `/tts`. Machine translation and dictionary lookup differ in request
(arbitrary text vs a citation form), in response (one rendering vs several
readings), and in failure mode (an engine is down vs the word is not in the
dictionary). One shape describing both is what produced today's `context`-
naming-the-engine workaround.

The split is also what satisfies *"somehow we need to not ask large text for
dict_cc if we know that it's for machine translation"* without inventing a
length guard: **dict.cc is not a provider of the kind that takes free text.**

## DF2 — the kind is `/definitions`

Operator's choice. Rejected alternatives and why they were offered:
`/dictionary` is singular and names *where the answer came from* rather than
what it is — the same mistake as naming it `/dictcc`; `/senses` collides with
the `senses` field; `/glosses` is jargon.

Accepted consequence: `definition` is the right field name for the thing a
candidate carries, which also answers the backlog's *"rename `text`?"* by
convention rather than invention — `/examples` already names its field
`example`, not `text`.

Honest limitation recorded: for `dictcc` and `google` a `definition` is a
target-language **equivalent**, not a definition in the lexicographic sense.
Only `lexin` (and `google` on `nb→nb`) returns a true definition. The operator
chose the name knowing this.

## DF3 — the candidate shape

```
{entry, definition, pos?, senses?}
```

- **`definition`** — the target-language equivalent, or the Norwegian
  explanation on `nb→nb`. One word or phrase; **never** several joined by `/`
  (see DF4).
- **`entry`** — the provider's own source-side term, **as written**: dict.cc's
  `fyr` and `å stille`, lexin's `stille opp (for)`. This is the backlog's
  *"some field like `transcript` … that just carries what is written there and
  for what is the translation"*. Per-candidate rather than top-level, so the
  lexin case — where the stored oppslagsord genuinely differs from the query —
  is visible. The `{…}` and `[…]` annotations are **not** part of `entry`;
  they are already in `senses`.
- **`pos`** — a **scalar**. The backlog: *"pos … doesn't make sense to be a
  list"*. It never held more than one value in practice: dict.cc's `adj adv`
  rows already split into two candidates (ST3), and lexin and google both
  report one class per group. A named `candidate-contract` exception, exactly
  as `/inflections` AF2 took.
- **`senses`** — a list, `/tts` TA5's notation and separator. See DF5.
- **no `gender`** — it is the `{article}` inside `senses`. `/tts` TA6's
  reasoning transfers unchanged: a separate field would repeat what the
  candidate already shows. smia still derives gender internally to order.
- **no `context`** — operator, 2026-12-08: *"it should all go to the senses"*.

Plus one top-level field, **`headword`**: what smia actually looked up after
stripping `å` and a leading article. One per response, not per candidate.

## DF4 — entries merge by `(pos, definition)`

This is the backlog's *"we need to think how to join multiple entries and
where to put the sense"*, and it finishes the never-built *"merge same text
entries by joining context with `/`"*.

The dev dump, `no_en`, is unambiguous about why the old key is wrong:

```
ball {m} [kule]  → ball        noun
ball {n} [dans]  → ball        noun
engelsk {m}      → English     noun
engelsk {n} [ubøy.] → English  noun
```

Grouped by `(pos, gender, sense)` those are four candidates, two of which say
`English` and two of which say `ball` — distinguishable only by a bracket
inside the text string. Grouped by `(pos, definition)`:

```
engelsk → {definition:"English", pos:"substantiv", senses:["{en}","[ubøy.] {et}"]}
ball    → {definition:"ball",    pos:"substantiv", senses:["[kule] {en}","[dans] {et}"]}
```

The multi-member `senses` list is exactly where TA5's shape earns its keep.

**The `/`-joined text is gone.** Today one candidate's text is its target
words joined with `/` (`"right/straight"`); under this key each target word is
its own candidate:

```
rett → {definition:"right",    pos:"adjektiv"}
       {definition:"straight", pos:"adjektiv"}
       {definition:"dish",     pos:"substantiv", senses:["[gastr.] {en}"]}
fyr  → {definition:"guy",        pos:"substantiv", senses:["[mann / uform. / coll.] {en}"]}
       {definition:"lighthouse", pos:"substantiv", senses:["[naut.] {et}"]}
```

No caller ever has to split a string again. Within a `pos` block, candidates
keep the provider's ranking (dict.cc `vt_usage` descending, then dict.cc's own
order; dump order for `dictcc_static`).

## DF5 — the sense notation absorbs labels

One bracket, ` / ` joined, optionally followed by `{article}` — operator's
choice of the three offered.

```
fyr     → senses:["[mann / uform. / coll.] {en}"]   and  ["[naut.] {et}"]
rett    → senses:["[gastr.] {en}"]
engelsk → senses:["{en}", "[ubøy.] {et}"]
lys     → senses:["[om farge / pale]"]
```

- Sense labels, register abbreviations (`uform.`, `coll.`, `ubøy.`) and
  dict.cc's subject tags (`naut.`, `gastr.`) all go in the one bracket,
  source-side labels before target-side ones, each set in its own order,
  deduplicated.
- **This reverses `/tts` TA5's "register labels are dropped" for this kind
  only.** On `/tts` a register says nothing about which recording to play; on
  `/definitions` it is how you tell `guy` from `fellow`. Deliberate, operator's
  call.
- Accepted loss, named: a reader cannot tell `mann` (a sense of *fyr*) from
  `coll.` (a register of *guy*) inside one bracket. The two-bracket form was
  offered and declined in favour of one convention.
- Gender is mapped to the article vocabulary (`{m}`→`{en}`, `{n}`→`{et}`,
  `{m/f}`→`{en/ei}`) before it is ever written — `candidate-contract`'s
  prohibition on `m`/`f`/`n` is unqualified and `article_for` already does it.
- A group contributing neither a sense nor a gender contributes nothing, and
  `senses` is **omitted entirely** when empty — never `[]`. Same rule as TA5.

## DF6 — dict.cc stays exact-headword; this is NOT `/tts`'s containment

`tts-afterfixes` TA7 reversed DT1 to containment, so `/tts {query:"stille"}`
offers recordings of `stille om`. That reversal is **scoped to `/tts`** and
does not propagate here. The operator's words: *"the translations for dict_cc
has to match the headword just as before, no superset"*.

The reason the two kinds differ is not inconsistency: a recording of a longer
phrase still teaches you how the word sounds inside it, whereas the
translation of `stille om` is not a translation of `stille`.

Comparison form is unchanged: `å`, a leading `en`/`ei`/`et`, case and
punctuation removed on both sides. Particles are **not** removed — `stille` ≠
`stille opp`.

## DF7 — lexin strips parentheses before comparing

Backlog: *"ignore the parenthesis in oppslagsord, `stille opp (for)`, so it
matches `å stille opp` query, but ignore all other partial matches, particle
included"*.

LX2 (exact comparison) stands; only the compared string changes. Any `(…)`
group is removed from the **provider's** headword, then the comparison runs
exactly as now:

```
query "å stille opp"
  "stille opp (for)" → compare "stille opp"  → MATCH   entry:"stille opp (for)"
  "stille"           → compare "stille"      → no match
  "stille opp noen"  → no match
```

The symmetric variant (also matching `stille opp for`) was offered and
declined. No partial matching is introduced; the particle is still significant.

The query side is unchanged — `parse_query` already reads a parenthesised
group as the `complement` (`inflections-afterfixes` AF5), and that reading is
not touched.

Everything else the backlog asks of lexin already holds after
`provider-contract-unify` LX1–LX4: `nb→nb` only, exact headword ignoring
`å`/`en`/`ei`/`et`, fuzzy hits dropped, and `pos`/gender used to sort. The
backlog's *"strip away anything that doesn't match"* is read as that headword
filter — **not** as filtering on the `pos` hint, which `X3` forbids
("orders, never filters").

## DF8 — google answers both kinds

Live probe, 2026-12-08, `sl=nb&tl=en&hl=nb&dt=t&dt=bd&dt=ss`, HTTP 200 from
this sandbox (the adapter's docstring warns of a 429; it did not reproduce):

```
lys  → dict [ {pos:"adjektiv",   base_form:"lys", terms:["light","bright"],
                entry:[{word:"light",  reverse_translation:["lys","lett"], score:0.56},
                       {word:"bright", reverse_translation:["lys"],        score:0.05}]},
              {pos:"substantiv", base_form:"lys", terms:["light","candle"]} ]
       synsets [ {pos:"substantiv", base_form:"lys", entry:[{synonym:["stearinlys"]}]} ]
rett → dict substantiv→court · adjektiv→straight · adverb→straight
       synsets substantiv → [rettighet] [matrett]
bok  → dict substantiv → book, booklet, volume
fyr, å stille opp → no dict[] at all
```

**The `pos` is the SOURCE word's.** `base_form` is Norwegian, the labels are
Norwegian (`adjektiv`, `substantiv`, `adverb` — already smia's canonical
vocabulary, no mapping), and `synsets` returns Norwegian synonyms. The claim
in `google_translate.py`'s docstring, and `provider-contract-unify` MT1/D2's
rationale, that these describe the English word is **withdrawn as wrong**.

So:

- **`nb→en` / `nb→de`** — one candidate per `dict[].entry[]` word, `pos` from
  its group, `entry` = `base_form`, and `reverse_translation` written as a
  sense with a `←` marker, inside the ordinary bracket so every provider uses
  one notation:

  ```
  {entry:"lys", definition:"light",  pos:"adjektiv",   senses:["[← lys / lett]"]}
  {entry:"lys", definition:"bright", pos:"adjektiv",   senses:["[← lys]"]}
  {entry:"lys", definition:"light",  pos:"substantiv", senses:["[← lys]"]}
  {entry:"lys", definition:"candle", pos:"substantiv", senses:["[← lys]"]}
  ```

  Ordered by `score` descending within a group where present. Coverage is
  patchy by nature — `fyr` and `å stille opp` return no `dict[]`, so
  `/definitions` returns **zero candidates**, which is honest: google has no
  entry for them. A zero-candidate response is a valid cacheable result, not
  an error (the existing rule).

- **`nb→nb`** — verified to return **synsets only**, no `dict[]`, with
  `sentences[].trans` the identity (`hus`→`hus`). Each `synsets[].entry` is
  one sense group, so each becomes one candidate:

  ```
  hus → {entry:"hus", definition:"eigedom",                         pos:"substantiv"}
        {entry:"hus", definition:"heimstad / bustad / heim / hytte", pos:"substantiv"}
        {entry:"hus", definition:"residens / stue / heimstad / stove / bustad / heim",
                                                                     pos:"substantiv"}
        {entry:"hus", definition:"kammer",                           pos:"substantiv"}
  rett→ {entry:"rett", definition:"rettighet", pos:"substantiv"}
        {entry:"rett", definition:"matrett",   pos:"substantiv"}
  ```

  A Norwegian string in `definition` is correct on this pair — it is lexin's
  whole pair — so google joins lexin as a second monolingual opinion. The
  synonyms of one group join with ` / `, the same separator used everywhere
  else, and are **deduplicated within a group** (`["stearinlys",
  "stearinlys"]` → `stearinlys`). Groups that overlap each other stay as
  Google grouped them.

- **`nb→en`/`nb→de` carry no synonyms at all.** A Norwegian synonym is not an
  English equivalent; putting `stearinlys` in an `nb→en` candidate list is a
  category error. There is no `synonyms` field on any kind.

Known-bad data, recorded rather than hidden: synsets leak Nynorsk despite
`sl=nb` (`eigedom`, `heimstad`, `bustad`, `stove`), and degrade badly on
common words (`bil` → `ause, øse, tut, slede, vogn`). The operator chose to
ship them on `nb→nb` knowing this — a wrong synonym there is cheap, and the
sense grouping is genuinely useful (`rett` → `rettighet` / `matrett`).

`synsets[].entry[].definition_id` is `""` on every row observed, so a synonym
group **cannot** be joined to a `dict[]` translation. That is why synonyms are
candidates of their own pair rather than senses attached to a translation.

## DF9 — ordering

`/definitions` takes the `pos` hint, applies it **after the cache read** and
**never filters** (X3, unchanged). The gender hint remains the article inside
`query`; there is no `gender` request field.

Order, major key first:

1. `pos` matches the hint — explicit, or read off the query's own text
   (`å stille` asserts *verb*, as `/tts` TA10 and `/inflections` IF2 do);
2. a `senses` entry whose `{article}` matches the article in `query`;
3. the provider's own ranking.

**Contiguity is `pos` blocks only.** `provider-contract-unify`'s
`(pos, gender)` guarantee is reversed for this kind: after DF4 a single
candidate can carry two genders (`ball` → `{en}` and `{et}`), so a block
defined on gender is no longer well-formed. An automatic fill takes the first
candidate and every following one with the same `pos`.

## DF10 — what is left on `/translations`

`{query, lang_from, lang_to, provider}` → `{provider, candidates:[{text}]}`,
exactly one candidate, from `google`, `bing` or `deepl`.

- `context` naming the engine is **removed**. It existed so a caller could
  tell a rendering from a dictionary sense (MT3); that is now enforced by the
  two being different endpoints, and the required top-level `provider` already
  names the engine.
- the `pos` hint is **no longer accepted** — with one candidate there is
  nothing to order. (It was specified as inert; an inert field is still a
  field a caller has to reason about.)
- `nb→nb` on this kind returns the identity (`hus`→`hus`). Harmless, not
  specified as an error.

## Open to the builder (tier 2)

- How the now-unreachable `translations` cache rows for `dictcc_api`,
  `dictcc_static` and `lexin` are retired — purge or key version. Same
  judgment call as IF9 / AF9 / PA11.
- The exact dict.cc register/label list, now that labels land **inside**
  `senses` instead of being dropped: a wrong classification costs a label's
  position in the bracket, never a dropped candidate. `REGISTER_LABELS` in
  `adapters/_dictcc_terms.py` is the starting point; extend it from observed
  payloads.
- Whether `google`'s two kinds share one adapter module or get two, and how
  the single HTTP call is shaped for each.
