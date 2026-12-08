## Context

Operator design session, 2026-12-08 (batch `shadow-smia-pronunciation`,
package *smia afterfixes /tts*). It amends `provider-contract-unify`'s `/tts`
requirements — notably **DT1**, which it reverses — and brings `/tts` into
line with the contracts settled for `/inflections` (`inflections-afterfixes`)
and `/ipa` (`ipa-afterfixes`).

Everything below was reproduced against the dev stack (`POST /tts`, every
provider) or checked against `pygmalion_audio` / `kaikki_entry` /
`dictcc_recording` and dict.cc's live API directly.

**Already fixed by `provider-contract-unify`, verified live, no work here:**
the `rett` adverb/adjective bug, the multiple en/de candidates for `å rense`,
and dict.cc's slowness (filtering happens before any fetch; cold 0.7 s).
The reported `stille om` ×2-identical-audio case no longer reproduces.

## Decisions

### TA1 — `/tts` candidates carry `dialect` and `place`, the same vocabulary `/ipa` uses

A recording that belongs to a dialect says so in `dialect` (one of the six
canonical values) and names its town in `place`. `voice` goes back to meaning
**the speaker**, and is absent when the provider has no speaker name.

Pygmalion's eight places are **already** in `ipa_dialects.KAIKKI_PLACE_TAGS`,
so this is a table lookup, not new linguistics:

| place | rows | dialect |
|---|---:|---|
| Oslo | 7 086 | east |
| Elverum | 3 904 | east |
| Stavanger | 3 454 | southwest |
| Bergen | 3 543 | west |
| Trondheim | 3 951 | central |
| Malm | 3 757 | central |
| Tromsø | 3 733 | north |
| Sandnessjøen | 3 922 | north |

Today the place is stuffed into `voice` (`voice: "Oslo"`), so `/tts` cannot
be filtered or ordered by dialect while `/ipa` can.

### TA2 — every take is kept, in the fixed dialect order

`led` has 16 pygmalion recordings (2 takes × 8 places). All are returned —
they are genuinely different audio and the operator picks a primary one for
cards — but in `DIALECTS` order rather than Oslo-first-then-arbitrary. As on
`/ipa`, **the order IS the priority**.

### TA3 — dialects are assigned to speakers by the operator, live

dict.cc names its contributor (`voice: "mtbboy1993"`, from the live API's
`rec.user`) and says nothing about dialect; `dictcc_recording` is only
`rec_id → sha256`. So the mapping has to be the operator's own.

A `speaker_dialect` table keyed on **`(provider, speaker)`** — not dict.cc
specific, so any future provider with named speakers uses it — holding one
canonical `dialect` value. `/tts` joins it and emits `dialect` once a speaker
is assigned, and **nothing before**: an unassigned speaker carries no
`dialect` key rather than a guessed one.

A page on `/smia/` lists every speaker smia has seen, assigned or not, with a
dropdown, so the operator assigns one the moment they hear it. The "seen"
list is derivable from the `/tts` cache rows; it needs no extra bookkeeping.

### TA4 — `transcript` replaces `context`

One field, one meaning, **always present** on every candidate from every
provider: the text the recording actually speaks. dict.cc's entry phrase
(`å stille`), pygmalion's stored word (`ei avis`).

`context` is dropped. It meant two different things — "this was not an exact
hit, here is the stored word" in pygmalion, "the headword I matched" in
dict.cc — and dict.cc's register labels were being parked in it as well.

### TA5 — `senses` is a list of dict.cc's own notation, with the article vocabulary

dict.cc's raw Norwegian term is `phrase {gender} [label] [label] …`. Real
data for `fyr`:

```
fyr {m} [uform.] [mann]          fyr {m} [brann] [også fig.]
fyr {n}                          fyr {m} [uform.] [ung mann]
fyr {m} [fyrtøy]
```

The singular `sense` string becomes a **list, one member per distinct
gender**, each written `[sense / sense / …] {article}`. Entries sharing a
gender are merged: their sense labels join with ` / ` inside one bracket
(operator amendment, 2026-12-08).

**Grouping is per CANDIDATE, over the entries that candidate reads for** —
not over every entry of the word. `fyr` returns two recordings, and each is
attached to entries of both genders:

```
fyr  sha fffbc511…  gender en+et  senses mann, fyrtøy
fyr  sha 87c819f7…  gender en+et  senses mann, brann, ung mann, fyrtøy
```

so each gets its own two-member list, e.g.
`["[mann / fyrtøy] {en}", "{et}"]` and
`["[mann / brann / ung mann / fyrtøy] {en}", "{et}"]`.

Computed from the live dict.cc data, for the unambiguous single-candidate
cases:

```
rett     → ["[direkte / riktig]", "[domstol] {en}"]
å stille → ["[et spørsmål]"]
bil      → ["{en}"]
stille   → omitted (the bare entry says nothing)
```

- **Grouping key is the mapped article**, "no gender" being its own group.
  Groups keep first-appearance order; sense labels keep theirs, deduplicated.
- **The gender mark is mapped to the article vocabulary**, not left as
  dict.cc's `m`/`f`/`n` (operator, 2026-12-08). `article_for` already does
  this: `m`→`en`, `f`→`ei`, `n`→`et`, `m/f`→`en/ei`. So **D2b holds
  unchanged** — no response anywhere spells gender `m`/`f`/`n`, and the
  candidate-contract needs no exception.
- **Register labels are dropped** (`uform.`, `også fig.`): they say how a
  word is used, not which sense it is. Accepted loss, operator's call.
- A group with **neither** sense nor gender contributes **nothing**, and
  `senses` is **omitted entirely** when it would be empty — never `[]`, per
  the candidate-contract.
- ` / ` with spaces is the separator already used for the joined `sense`
  string and by `merge_articles`; this keeps one convention.

This is what makes `et fyr` and `en fyr` **visible** on the dict.cc side:
`{et}` and `{en}` are separate members, so the operator can see the word has
a neuter reading at all. It does not *separate the recordings*: both `fyr`
recordings are attached to entries of both genders, so gender — TA9's weakest
key — cannot order them apart. Pygmalion cannot do either (TA12).

### TA6 — `/tts` carries no `gender` field

Gender is **derivable** from what the candidate already shows — dict.cc's
`{en}` inside `senses`, pygmalion's article inside `transcript` — so a
separate field would repeat it.

smia still derives gender **internally** to order candidates (TA9's third
key). It is simply not emitted. This is a named `/tts` exception to the
candidate-contract's gender requirement, recorded there the way
`/inflections`' scalar `pos` was.

### TA7 — matching is containment: supersets yes, subsets never

In the operator's words: *try the exact headword, and also provide every
recording that **contains** it — but never provide `stille` for `stille om`.*

- the **headword** is the query with `å` and a leading `en`/`ei`/`et`
  removed, case- and punctuation-insensitive. Particles are **not** removed:
  `stille` ≠ `stille om`;
- a recording whose transcript **contains** that headword is offered;
- a recording whose transcript is a **subset** of it never is.

This **reverses DT1** (`dict.cc /tts returns only exact-headword
recordings`), whose own scenario drops `rett og slett` and `å ha rett` for
`rett`. Measured: dict.cc holds ~9 expressions containing `stille` with audio
that `/tts {query:"stille"}` returns none of.

It also **removes pygmalion's tier-3** match, which answers `stille opp` with
two recordings of `stille` — verified today. Tier 2 stays: `normalize_match_key`
ignores articles, `å`, case and punctuation on both sides, so `avis` finding
`ei avis` is an **exact** match under this rule, not a subset.

### TA8 — a superset is listed, not downloaded

DT1 existed to fix a real complaint: `rett` used to download 20 clips. The
containment rule must not undo that, and the operator's own backlog names the
way out — *"the context and link should be available even before we load
audio"*.

- an **exact** headword match is returned with its audio fetched (`sha256`);
- a **superset** match is returned as metadata only: `transcript`, `senses`,
  `audio: true`, and **no `sha256`**. Nothing is downloaded for it;
- the caller fetches one by calling `POST /tts` again with that exact
  transcript, which already works (`stille om` → `å stille om`, verified).

This is the pattern `/examples` already uses for dict.cc recordings, so it is
not a new idea in this service.

### TA9 — candidate order: part of speech, then headword, then gender

Operator's hierarchy, major key first:

1. **`pos`** matches the hint;
2. **headword** equals the query's headword (`stille` before `stille om`);
3. **gender** matches the gender read from the query's article — derived
   internally (TA6), not emitted.

Within one bucket the provider's own order is kept, and for pygmalion the
dialect order (TA2) applies.

### TA10 — the text's own PoS signal is read

`/inflections` (IF2) and `/ipa` both read the query through `parse_query`, so
`å stille` asserts *verb*. `/tts` does not, and answers `å stille` with the
**adjective** first. It now reads the signal the same way: an explicit `pos`
hint wins, the text's signal backs it up. Ordering only.

### TA11 — `lemma` is rejected with 400

`/ipa` rejects it (PA8); `/tts` silently accepts and ignores it. Same
treatment, same reason.

### TA12 — pygmalion gender comes from its stored article

3 897 of 33 350 pygmalion rows store an article (`en fest`, `et bord`,
`ei seng`) — 11.7%. Gender is derived from it for ordering (TA9).

`fyr` is stored **bare** in every row, so pygmalion cannot tell `et fyr` from
`en fyr`; nothing is guessed. dict.cc can, and does (TA5).

### TA13 — `/links` is a new kind; `forvo` and `filmot` leave `/tts`

`forvo` and `filmot` are registered as `/tts` providers but return
`{"candidates": [], "url": …}` — **always zero candidates**, plus a top-level
`url` no other provider emits. Neither has a free API and that is permanent
(D-T3), so they can never return audio. They are the single biggest reason
`/tts` providers "are all so different".

`POST /links {query, lang}` returns **every** link provider at once:

```json
{"query": "hygge", "links": [
  {"provider": "forvo",  "url": "https://forvo.com/word/hygge/#no"},
  {"provider": "filmot", "url": "https://filmot.com/search/hygge/1?gridView=1&lang=no"}]}
```

This is the **one kind that does not take a `provider`** (operator's choice):
"here are the places to check by hand" is only useful as a list, and there is
no answer to choose between. Recorded as a deliberate, named exception to
"the caller names exactly one provider per call" — it is not a precedent for
the kinds that return data.

No network call happens; the URLs are a pure function of `(text, lang)`, as
today. `/tts` is left meaning exactly "audio bytes exist", so an empty
`candidates` from it becomes a real answer instead of a permanent one.

### TA14 — cache

Pre-change `/tts` rows are not served, by the same cache-key version
mechanism IF9/AF9/PA11 used (`TTS_CACHE_VERSION` in the cache input). Every
decision above changes the stored shape.

## Risks / Trade-offs

- [Supersets make the list long] → they carry no audio and sort after every
  exact match (TA9), so the first candidate is unchanged.
- [Two candidate shapes, with and without `sha256`] → `audio: true` marks the
  difference explicitly, and it is the shape `/examples` already returns.
- [Register labels lost] → operator's explicit call; they describe usage, not
  sense, and dict.cc's own site is one click away via `/links`.
- [Removing tier 3 loses audio for particle verbs] → it was the **wrong**
  audio. Pygmalion has ~180 words and no particle-verb recordings.
- [`/links` takes no provider] → named exception, and it returns URLs rather
  than provider answers, so nothing is being chosen between.
- [Breaking the shape again] → stabbur's `stabbur-tts-audio` has not been
  built, and `hover-translate` does not call `/tts`.

## Not in scope

- **kaikki `/tts` coverage.** 2 345 words have audio but the set is dominated
  by suffix fragments (`-abel`, `-else`, `-en`); `vann`, `mann` and `bok` have
  recordings, `hus`, `bil`, `stille`, `lys` and `rett` do not. That is the
  upstream dump, not a defect here.
- **The dev-data hazard**: the smia test suite DELETES `pygmalion_audio`,
  `tts_audio`, `dictcc_recording` and `lookup_cache` when run against the dev
  database. It reduced `pygmalion_audio` to 2 rows during this session and it
  was restored from the committed manifest. Noted in OPERATOR-CHECKLIST.md;
  not a product change.
