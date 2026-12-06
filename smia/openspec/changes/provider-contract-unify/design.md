# Design — provider-contract-unify

Settled with the operator in the design session of batch
`shadow-smia-pronunciation`, walked **one type and one provider at a time**
(operator's explicit request). Sections are appended as each provider is
locked in; a type/provider with no section here is not yet designed.

## Cross-type contract

### D1 — smia owns normalisation, PoS and the order; stabbur is a pure client

Operator choice among three splits ("unified shape only" / "plus a smia
best pick" / "smia does all of Prefill"): **unified shape plus a smia best
pick.** Every kind returns one normalised shape for all its providers;
smia orders candidates so that the order alone says what stabbur takes
(D4). stabbur still walks the operator's provider order (D70 — no
fan-out in smia), but per provider it takes the leading group (D4) verbatim,
with no parsing, splitting or re-ordering.

"smia does all of Prefill" was rejected: it would reverse D70 and make
smia hold the operator's provider preferences.

### D2 — `pos` is a structured field, in stabbur's Norwegian vocabulary

Every candidate of every kind that knows a part of speech carries
`pos ∈ {substantiv, adjektiv, verb, adverb, preposisjon, konjunksjon,
pronomen, determinativ, interjeksjon, subjunksjon}` — the first six being
stabbur's canonical set (`stabbur/ui/ui.js` `POS`,
`stabbur/scripts/import/normalize.py` `CANONICAL_POS`), the rest the
Norwegian names of the remaining word classes so nothing has to fall back
to a raw provider string. A provider's own vocabulary (dict.cc
`noun/adj/adv/verb`, kaikki `noun/conj`, ordbank `subst/prep/konj`) is
mapped inside smia and never leaks. Absent when the provider gives no
PoS. `context` becomes human-readable text only — it no longer carries a
machine-parsed `[tag]` prefix.

### D3 — optional `pos` request field orders, never filters

`/translations` (and every other kind as its design lands) accepts an
optional `pos` in the D2 vocabulary. Candidates whose `pos` equals it sort
first (stable); no candidate is ever removed on account of PoS. The hint is
part of the cache key's input only insofar as ordering is applied **after**
the cache read — the cached payload is the unordered provider answer, so a
different hint never re-hits the provider.

This rewrites `smia/CLAUDE.md`'s section "Part of speech is an ordering
signal, never a filter": "never a filter" stands; "the ordering is the
caller's" and "neither accepts a `pos` parameter" are reversed.

### D4 — the order is the pick (no flag)

*(Revised twice on 2026-12-02/03. First: one `best` candidate shown with a
label. Then: a `pick: true` flag on every candidate of the top group.
Finally the operator: "there should be no pick, it's already understood
from the order of the responses".)*

No candidate carries a `best` or `pick` field. Instead smia guarantees that
candidates of one **(pos, gender)** group are **contiguous**, groups ordered
by the provider's rule (hint matches first). stabbur's Prefill takes the
**leading group**: the first candidate and every following candidate with
the same `pos` and `gender` (absent equals absent), stopping at the first
that differs. "Pick the top-rated suggestion matching pos/gender, but if
there are more matches, add them all."

## /translations

### dictcc_api (locked 2026-12-02)

What the raw `app_translations.php` entry offers (`term2` = Norwegian side
for `dir=2`, `term1` = target):

| field | example | used today | used after |
|---|---|---|---|
| `entry_type` | `noun` / `verb` / `adj` / `adv` / `""` | as `[tag]` in context | mapped to `pos` (D2); `""` (sentences) never matches anyway |
| `{m}` `{f}` `{n}` `{m/f}` in `term2` | `fyr {m}`, `bok {m/f}` | verbatim in context | `gender` field + ordering |
| sense label `[…]` in `term2` | `[mann]`, `[brann]`, `[slekt Fagus]`, `[om farge]`, `[et spørsmål]` | verbatim in context | kept in the candidate text, grouping words |
| register label in `term2` | `[uform.]`, `[ubøy.]`, `[også fig.]` | verbatim in context | dropped from the text, kept in `context` (T4) |
| `{gender}` / `[note]` in `term1` | `Buch {n}`, `Typ {m} [ugs.] [Kerl, Bursche]`, `guy [coll.]` | in text | stripped from text, kept in `context` |
| `vt_usage` | `quiet` 7, `still` 2 | no | orders words and candidates |
| `sort_num` | 16 noun, 12 adj, 24 phrase | no | tie-break after usage |

**T1 — exact match only.** An entry survives only when its `term2`,
stripped of every `{…}` and `[…]` group, a leading `å `, surrounding
whitespace and case, equals the query stripped of a leading
`en`/`ei`/`et`/`å` the same way. Everything else — sentences (`Har du
fyr?`), phrasal verbs (`å stille ut`), compounds and multiword nouns
(`e-bok`, `grønt lys`) — is dropped. Operator: "when i query "stille" it
should really match only that one word". A multiword query matches a
multiword entry by the same rule (`stille ut` → `å stille ut`).

**T2 — gender.** Each noun entry's gender is read from its `{…}` group:
`m`, `f`, `n`, or `m/f` (dict.cc's Bokmål two-gender mark). The query's
article gives a gender hint: `en` → matches `m` and `m/f`; `ei` → matches
`f` and `m/f`; `et` → matches `n`. No article → no gender hint.
`/translations` also accepts an optional **`gender` request field**
(`m`/`f`/`n`/`m/f`) — stabbur sends it from a noun note's inflections
article, because its notes usually store the bare `fyr` with the article
in `inflections`. An explicit `gender` wins over an article in `text`.

**T3 — one candidate per (pos, gender, sense).** *(Revised 2026-12-02:
first locked as one candidate per (pos, gender) with senses joined by
` · `; the operator then asked for each sense as a separate row and a
separate stored translation.)* All surviving entries with the same mapped
PoS, (for nouns) gender, and Norwegian sense label (the `[…]` groups of
`term2`, joined with `, ` when several) become one candidate, carrying
`pos`, for nouns `gender` (`m`/`f`/`n`/`m/f`), and `sense` when labelled.

**T4 — candidate text.** The candidate's target words are joined with `/`;
when the candidate has a sense label it follows in brackets and **is part
of the stored text** (operator: "store with label") — `Typ/Kerl [mann]`.
An unlabelled candidate has no bracket — `quiet/still/silent`. Target-side `{gender}` and `[notes]` are
stripped from the words and listed in `context`. **Register labels are not
sense labels**: smia keeps a short list of dict.cc's register/grammar
abbreviations (`uform.`, `ubøy.`, `også fig.`, `fig.`, `formell`,
`sjelden`, `uvanl.`, `pej.`, … — the builder completes it from observed
payloads) and moves them from the label into `context` (operator choice
over "every bracket is a label"). Worked example (`fyr`, NO→DE) — four
`substantiv`/`m` candidates and one `n`:

```
Typ/Kerl [mann]        substantiv m   usage 29   ┐
Feuer [brann]          substantiv m   usage 23   │ leading group:
Bursche [ung mann]     substantiv m   usage 12   │ Prefill adds all four
Feuerzeug [fyrtøy]     substantiv m   usage 3    ┘
Leuchtturm             substantiv n   usage 16
```

(History: the operator first chose "merge, keep sense labels" and "group by
sense, clean" — one ` · `-joined candidate — then, seeing the mockup,
asked for each sense to be its own row and its own stored translation.
Target notes stay out of the text either way.)

**T5 — order.** Words within a candidate by `vt_usage` descending, then
`sort_num`, then dict.cc's order. Candidates are ordered **by group** —
a group is all candidates sharing (pos, gender), kept contiguous (D4):
groups whose `pos` equals the hint first; then (nouns) groups whose gender
matches the gender hint; then by the group's highest `vt_usage`; then
dict.cc's order. Within a group, candidates by their highest `vt_usage`.
Without a hint, `fyr` NO→DE is therefore Typ/Kerl, Feuer, Bursche,
Feuerzeug (the m group, top usage 29) before Leuchtturm (n, 16).

Worked examples (expected, from the raw payloads captured in design):

| query | hint | leading group (NO→EN, Prefill stores each as a row) | rest |
|---|---|---|---|
| `en fyr` | — | `guy` (substantiv, m) | `lighthouse` (n) |
| `et fyr` | — | `lighthouse` (substantiv, n) | `guy` (m) |
| `stille` | adjektiv | `quiet/still/silent` | `to ask [et spørsmål]` (verb) |
| `stille` | verb | `to ask [et spørsmål]` | `quiet/still/silent` |
| `rense` | — | `to clean/to purify` (verb) | — (`rense opp` dropped) |
| `lys` | adjektiv | `bright`, `fair [om farge]` | `light` (substantiv, n) |
| `fyr` (NO→DE) | substantiv | `Typ/Kerl [mann]`, `Feuer [brann]`, `Bursche [ung mann]`, `Feuerzeug [fyrtøy]` | `Leuchtturm` (n) |

**T6 — query variants.** `query_variants` still produces the lookups
(`å rense` → `å rense`, `rense`); entries are deduplicated by dict.cc `id`
before grouping, so a variant that returns the same entry twice adds
nothing.

hover-translate (external, D154) keeps working: `text` and `context`
remain; `pos`/`gender`/`sense` are additive.

### dictcc_static (locked 2026-12-02)

The local import of dict.cc's `no-en.txt` / `no-de.txt` dumps: the same
term format as `dictcc_api` (`fyr {m} [uform.] [mann]`, `Typ {m} [ugs.]`),
plus a word-class column and a subject-tag column (`[naut.]`, `[gastr.]`,
`[T] [zool.]`), but **no usage score**. Today it groups by
`(word class, subject tags)`, so `fyr` NO→EN splits into guy/lighthouse
only because one row carries `[naut.]`, and NO→DE returns one blob
`Feuer {n} [auch fig.]/Feuerzeug {n}/Kerl {m}/Typ {m} [ugs.] […]/Bursche {m}`.

**ST1 — one shared parser.** `dictcc_static` applies `dictcc_api`'s rules
T1–T6 through the **same code** (term parsing, exact match, gender,
(pos, gender, sense) grouping, register list, target notes to `context`,
`pos`/`gender` hints, contiguous groups). Only the row source differs.

**ST2 — order without usage.** Where `dictcc_api` orders by `vt_usage`,
`dictcc_static` uses dump order (import `id`).

**ST3 — word-class column.** `noun`/`verb`/`adj`/`adv`/`prep`/`conj`/
`pron` map via D2. `adj past-p` and `adj pres-p` (and bare `past-p`) count
as `adjektiv`. `adj adv` rows count for **both** an `adjektiv` and an
`adverb` candidate (so a `pos: adverb` hint finds them). Empty word class
is a phrase/sentence — T1 drops those anyway.

**ST4 — subject tags** (`[naut.]`, `[gastr.]`, `[T] [zool.]`) go into
`context`, never the text and never a grouping key.

### lexin (locked 2026-12-03)

Raw `findwords` rows `{id, type, text}`, `type` = `<dict>-<field>`
(`N-`/`E-` the two Bokmål editions, `B-` the English learners'
dictionary); fields `lem`, `kat`, `def`, `kom` (register: `uformelt`),
`eks`, `idi`, `mor` (inflection line), `utt`, `sms`, `grm`.

Found in design: the **`engelsk` dictionary is not a translation of the
Norwegian one** — it is an English monolingual dictionary searched by the
query string: `fyr` → `FYI`, `rense` → `tense/rent/rehearse/…`, `lys` →
`dark/gloomy` (their definitions say "as opposed to ^lys^"). No request
flag (`includeEngLang=1`, `lang=engelsk`) links the two. And `nb→nb`
returns fuzzy hits for other headwords whose definitions mention the query
(`fyr` → `brann`, `fyrstikk`, `ildsfarlig`, …; `stille` → `framstille`,
`stille opp`, `stille ut`, …). LEXIN takes no PoS parameter.

**LX1 — the `nb→en` pair is removed.** `lexin` answers `/translations`
only for `nb→nb` (Norwegian definitions). Any other pair is the existing
unsupported-pair error.

**LX2 — exact headword only.** An entry survives only when its `lem`
equals the query with a leading `en`/`ei`/`et`/`å` and case removed.

**LX3 — one candidate per definition**: `text` = the definition,
`pos` = `kat` mapped via D2 (`verb_no_partisipp` → `verb`; `N-kat` used
when `E-kat` is empty), `gender` for nouns from `mor`: leading `en` → `m`,
`ei` → `f`, `ei (en)`/`en (ei)` → `m/f`, `et` → `n`; with no article, the
definite singular ending (`-et` → `n`, `-a` → `f`, `-en` → `m`). Register
(`kom`, e.g. `uformelt`) goes to `context`.

**LX4 — order.** (pos, gender) groups contiguous (D4): pos hint, then
gender hint (`gender` field or the query's article), then LEXIN's
response order; within a group, LEXIN's order.

| query | leading group | rest |
|---|---|---|
| `en fyr` | `en mann, en kar` · `flamme, ild; et brennende materiale` (m) | `et lysende tårn …` (n) |
| `et fyr` | `et lysende tårn som skal vise vei …` (n) | the two m senses |
| `stille` + adjektiv | `uten bevegelse, helt i ro` · `som ikke snakker …, taus; rolig, fredelig` | three verb senses |
| `stille ut` | `vise for publikum` (verb) | — |

### google, bing, deepl — one blanket rule (locked 2026-12-06)

The three machine-translation providers are walked as **one rule**
(operator choice over a per-provider walk): each returns a single
rendering of the query with no sense, no gender and no part of speech in
its payload, so there is nothing per provider to unify.

**MT1 — one candidate, no PoS.** Each answers with exactly one candidate:
`text` = the engine's rendering, **no `pos`, no `gender`, no `sense`**.
D2's "absent when the provider gives no PoS" applies; nothing is guessed
from the query.

**MT2 — the hints are accepted and inert.** `pos` and `gender` are
accepted (the request shape is one shape for every provider) and change
nothing: a single candidate has no order to change, and no candidate is
ever dropped (D3).

**MT3 — `context` names the engine.** `context` = the engine's own name
(`Google Translate`, `Bing Translator`, `DeepL`) so a machine rendering is
never mistaken for a dictionary sense in the sheet. No other field.

**MT4 — unchanged otherwise.** Query variants, language pairs, caching and
error behaviour stay as they are. D70 stands: the caller names the
provider.

## /tts

Walked 2026-12-06. The type's provider set is unchanged — `dictcc_api`,
`kaikki`, `pygmalion`, and the two manual-link providers `forvo` and
`filmot`. (ElevenLabs stays unregistered; piper is still out.)

### X1 — type-wide: base form only, with both hints (locked 2026-12-06)

`/tts` accepts `{text, lang, provider, pos?, gender?}` — the same hint
pair `/translations` takes (T2), because the same dict.cc entries are
being chosen between. This **reverses** the tts-api rule "the request
SHALL NOT accept a part-of-speech parameter. Ordering by part of speech is
the caller's".

smia reduces `text` to its **base form** with the same parsing
`/inflections` uses (IF2): parentheses ignored, a leading `å`, `en`, `ei`,
`et` removed (the article is kept as a gender hint, exactly as T2 does),
a trailing particle or `seg` kept. **An inflected form is never resolved
to its lemma** (operator: "inflected form should not be returned") — a
query for `husene` finds no recording rather than playing `hus`.
Pygmalion keeps its existing fuzzy tiers 2/3, which are its only coverage
and already label themselves with `context`.

### X2 — type-wide: the order is the pick, the caller takes the first

D4's leading-group rule is about a kind that stores several rows.
`/tts` stores **one** recording per note, so the rule for `/tts` is:
candidates are ordered, hint-matching ones first, and the caller takes
**`candidates[0]`** of the first provider in its order that answers.
No `best`, no `pick`, no grouping obligation.

### X3 — type-wide: `pos` may be a list, and is absent when the data is word-level

A recording is of a **sound**, not of a sense, so one recording routinely
belongs to several entries. A candidate therefore carries `pos` as a
**list** (the `/ipa` precedent, candidate-contract) holding every PoS the
recording is filed under, and `gender` as a list likewise. A hint matches
when it appears in the list. A provider whose recordings are word-level
by construction carries **no `pos` at all** (kaikki, X6) rather than a
list that is always "every PoS this word has".

### dictcc_api (locked 2026-12-06)

Measured live during design (`ajax_get_audiorecordings.php` + the
recording endpoint, `rett` and `stille`, both pairs):

| finding | evidence |
|---|---|
| one recording serves every sense | `rett`: rec `1332731` (user `mtbboy1993`) is listed by 8 entries spanning `adv`, `adj`, `adj adv` and `noun {m}`, in **both** DENO and ENNO |
| `sha256` is **not** a stable identity | rec `1364238` fetched three times: 11904 bytes every time, hashes `17ee…`, `fa62…`, `17ee…` — dict.cc serves two differently-encoded copies of one take |
| most fetches are waste | `rett` downloads 20 recordings, of which **1** is the word (`rett og slett`, `å ha rett`, `Kunden har alltid rett.`, `rett vinkel`, … are the rest) |
| `entry_type` can be multi-PoS or empty | `adj adv`; `''` for sentences |
| unused data | `vt_usage`, `{m}`/`{n}` gender, `[sense]` brackets, the speaker's country |

**DT1 — exact headword only.** A recording survives only when its entry's
Norwegian phrase, stripped exactly as T1 strips it, equals the X1 base
form. `rett` → one fetch instead of twenty. Phrase recordings are not
lost to the operator: `/examples` already turns dict.cc's multi-word
entries into `expression` candidates carrying `audio: true`, which is
where a phrase's recording belongs.

**DT2 — eager fetch stays.** Bytes are still downloaded inside the
lookup; DT1 alone removes the slowness (operator chose this over a
lazy `audio: true` + fetch-on-demand protocol). `/tts` candidates
therefore always carry a real `sha256`.

**DT3 — identity is `rec_id`, never the content hash.** Deduplication,
across entries and across both language pairs, keys on dict.cc's
recording id. smia additionally **memoises `rec_id → sha256`** (a stored
mapping, not a cache read) so one take keeps one hash forever — without
it, a lookup after the lookup-cache row expires re-downloads the other
encoding and stabbur stores a second blob of the same recording.

**DT4 — one candidate per recording, carrying every entry it reads for.**
The surviving entries are grouped by `rec_id`; each group is one
candidate:

- `sha256`, `source: "human"`, `voice` = the dict.cc user name (unchanged);
- `context` = the phrase read, dict.cc's own form verbatim, infinitive
  marker included (unchanged rule, `å stille`), with the `{…}` and `[…]`
  groups removed;
- `pos` = the **list** of every contributing entry's mapped PoS, in
  descending `vt_usage` of the entry that carries it (`rett` →
  `[substantiv, adverb, adjektiv]`); an entry with `entry_type: ''` adds
  nothing;
- `gender` = the list of genders of the contributing noun entries (`rett`
  → `[m]`); absent when no contributing entry is a noun;
- `sense` = the contributing entries' Norwegian sense labels joined
  ` / ` (`rett` → `riktig / direkte / domstol`); absent when none is
  labelled.

Computer-generated audio is still never offered, and the recordings
endpoint is still the only availability signal (both unchanged).

**DT5 — order.** Candidates whose `pos` list contains the hint first,
then (nouns) those whose `gender` list contains the gender hint, then by
the highest `vt_usage` among the contributing entries, then dict.cc's
order. With DT1 in force most queries yield one candidate.

This closes the operator's three dict.cc `/tts` items: the `rett`
adjective/adverb bug (DT4 — the recording now matches either hint), the
"two identical audios with different sha" for `stille om` (DT3 — one
recording, two encodings), and the slowness (DT1).

### kaikki (locked 2026-12-06)

Measured in the dev database: **2630** `sounds[]` items carry an
`mp3_url` across **2345** distinct words, but only **2205** distinct urls
— because kaikki stores the *same* `sounds` array on every PoS row of a
word (`hus` noun + verb, `lys` adj + adv, `synonym` adj + noun), and the
adapter has no deduplication at all, so it downloads and returns one
recording several times. Only **40** items carry dialect `tags`
(`["Fredrikstad", "dialectal"]`) and only **140** are speaker-named
(`LL-…`); the rest are boilerplate filenames
(`NB - Pronunciation of Norwegian Bokmål «abort».ogg`, `nb-abandon.ogg`).

**KT1 — one candidate per distinct `mp3_url`**, deduplicated across the
word's PoS rows before anything is fetched.

**KT2 — no `pos`.** kaikki recordings are word-level by construction
(X3), so candidates carry no `pos` and no `gender`. The hints are inert
for this provider.

**KT3 — `voice` where the data has one**: the dialect from the sound
item's `tags` (`Fredrikstad`) when present, else the speaker name parsed
out of an `LL-…` filename, else absent. A boilerplate filename yields no
`voice` and no `context` — it says nothing a candidate row should repeat.

**KT4 — matching.** The X1 base form, matched case-insensitively against
`kaikki_entry.word` (today's lookup is exact and case-sensitive). No form
resolution (X1).

### pygmalion (locked 2026-12-06)

Unchanged. Its candidate shape (`sha256`, `source: "human"`,
`voice` = dialect, `context` on a fuzzy-tier match) already is the unified
shape; its tier matching, Oslo-first ordering and sha256 dedupe stay as
specified. It carries no `pos` (the corpus has none) and the hints are
inert. The only type-wide rule that reaches it is X1's "no inflected
resolution", which it already satisfies by never inflecting.

### forvo, filmot (locked 2026-12-06)

Unchanged — `{candidates: [], url}` (operator chose this over unifying
them into `candidates: [{kind: "link", url}]`). They remain links at the
bottom of stabbur's Audio sheet, never boxes, and the `/examples`,
`/ipa` and `/inflections` walks left them alone for the same reason:
a hand-opened link is not a candidate and one code path would be bought
with a shape change in every client.

## Not yet designed

Nothing. Every kind (`/translations`, `/ipa`, `/inflections`,
`/examples`, `/tts`) and every provider of this package is locked; the
`/ipa`, `/inflections` and `/examples` sections live in
`smia/openspec/changes/smia-provider-unification`.
