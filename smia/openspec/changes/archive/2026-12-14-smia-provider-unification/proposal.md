# Proposal — smia-provider-unification

> **Design in progress** (batch `shadow-smia-pronunciation`, package *smia
> provider data, PoS ownership & responses*). Captured provider by provider
> as the operator locks each one in. Do not build until the batch manifest
> marks the package `designed`.

## Why

smia returns each provider's data almost verbatim and stabbur's `ui.js`
compensates: it parses `[noun]` tags out of context strings, maps PoS
vocabularies, orders by PoS, strips and joins IPA, and picks "the first
candidate" even when it is the wrong part of speech. Every provider quirk is
solved again in the client. The operator wants stabbur to be a pure UI client
of smia: **smia owns provider knowledge** — cleaning, unifying the shape per
type, carrying part of speech as data, ordering by an optional PoS hint, and
ordering candidates so the first one is the one to take.

## What Changes

Cross-type contract (decided 2026-12-01, applies to every kind as it is walked):

- Every candidate carries `pos` as a **list** drawn from the thirteen
  canonical values — `substantiv`, `verb`, `adjektiv`, `adverb`,
  `preposisjon`, `konjunksjon`, `subjunksjon`, `pronomen`, `determinativ`,
  `interjeksjon`, `egennavn`, `tallord`, `uttrykk` — identical in smia and
  stabbur, defined once in `candidate-contract`; omitted when the PoS is
  unknown, never an empty list. *(Amended twice: 2026-12-02 from six values
  to thirteen, IF8; 2026-12-06 from scalar-or-list to always a list, in the
  unification review.)*
- **Every kind shares one request vocabulary** (2026-12-06, BREAKING):
  the identifying field is `query`, `/translations` names its languages
  `lang_from`/`lang_to`, and **no kind accepts a `gender` field** — a
  gender hint is the article inside `query`.
- **Gender is display-only and spelled as an article** (`en`, `ei`, `et`,
  `en/ei`); `m`/`f`/`n` is gone from the API, and `/inflections` no longer
  reports `detected.gender` at all (the lemma carries the article).
- **Every kind answers `{provider, candidates: [...]}`** — one flat list.
  `/ipa`'s six `groups.<dialect>` keys are replaced by a `dialect` field on
  each candidate, in fixed dialect order, missing dialects omitted.
- Requests MAY carry an optional `pos` hint. It **orders, never filters**:
  the same candidates come back with or without it. This amends
  `smia/CLAUDE.md`'s "ordering is the caller's" rule; "never a filter" stands.
- ~~Each response flags **smia's best pick** (`best: true` on at most one
  candidate), so the caller takes it instead of guessing — except
  `/examples`, where stabbur picks the first N per example type.~~ *Amended 2026-12-02: order-only, no `best` on any kind; the caller takes the first suitable candidate.*

`/examples` (decided 2026-12-01):

- **BREAKING** the candidate field `text` is renamed `example`, for all five
  providers. Only stabbur's enrichment panel consumes `/examples`.
- Candidates gain display-only `translations?` (`{en?, de?}`, same-sense
  texts joined `/` — amended 2026-12-02 from a single English `translation`),
  `pos?`, `sense?`, `expression_examples?`, `audio?` and a required `type` from one shared vocabulary —
  `expression` · `example` · `quotation` · `sentence` (stabbur stores only
  `example`). This reverses the examples-api rule "candidates carry no
  translation".
- **kaikki**: own-list examples resolved through the queried word's lemma(s),
  plus a new full-text search over all kaikki example texts; 6-tier PoS/form
  ranking with quotations after tier 6; source-data repair (swapped
  English/Norwegian fields, inline `—` translations) and junk removal
  (citations/URLs, English text).
- **ordbokene**: article PoS on every candidate; senses with placeholders
  and linked lemmas resolved; `brukt som adverb:`-style notes become the
  examples' `pos`; fixed expressions (sub-articles) become `expression`
  candidates carrying their own examples, ranked before all examples.
- **lexin**: only entries whose headword is the queried word (phrasal verbs
  and compounds dropped); entry PoS; idioms become `expression` candidates
  with their parenthesised meaning as sense; expressions first.
- **tatoeba**: imports Tatoeba's English links (75% coverage, all versions
  joined ` / `) and `idiom`/`proverb` tags (→ `expression`); expressions
  first, then exact-form sentences.
- **leipzig**: caption/byline/boilerplate junk rejected; the corpora's
  adjacent-word collocations become up to 5 `expression` candidates (`stille
  opp`, `stille seg`…) with corpus sentences as their examples; exact form
  first, other inflections ranked lower.
- **dictcc_api** (new `/examples` provider, operator addition 2026-12-02):
  dict.cc's multi-word entries ("N Words: verbs/nouns/others") as
  `expression` candidates — PoS from the entry type (others → none),
  bracket glosses → sense, labels dropped, `translations {en, de}` from
  ENNO/DENO, `audio: true` when a human Norwegian recording exists (fetched
  through `/tts` only when a note is created).
- Every examples provider answers an inflected query (kaikki and dictcc_api
  newly).

`/ipa` (decided 2026-12-01/02; type-wide + nst, other providers still to be walked):

- **BREAKING (`/ipa` response shape):** `/ipa` answers one flat `candidates`
  list, each candidate carrying `dialect` (`standard`, `east`, `southwest`,
  `west`, `central`, `north`), in that order, never merged across dialects, a
  dialect with no data contributing no candidate. The `mode` / `tokens` /
  `joined` shapes and the `variety` string are removed. *(Amended
  2026-12-06: first specified as six always-present `groups` keys.)*
- `/ipa` accepts an optional `pos` hint. Each candidate carries a `pos` list in
  stabbur's Norwegian vocabulary. Inside a group, candidates are ordered with
  PoS-matching ones first. Order is priority (no `best`; X1 amended to order-only for every kind).
- Multi-word input is assembled **in smia**, separately per group, following the
  operator's parentheses convention (outside: dictionary stress; inside: unstressed,
  rendered in parentheses).
- Unified IPA notation: `'` = toneme 1, `"` = toneme 2, `ˌ` = secondary stress. No
  delimiters and no syllable dots.
- **nst:**
  - Keeps PoS and morphology at import.
  - Imports `newwords_2022.csv` and the `.pron` alternative pronunciations.
  - Imports the dialect lexica, spoken registers only, from the disk-only
    `nb_uttale_leksika.zip`.
  - Derives consonant length.
  - The standard import no longer depends on the dialect zip.

`/inflections` (decided 2026-12-02, design IF1–IF9):

- **Provider set = `ordbank`, `kaikki`.** `dictcc_api` is removed from
  `/inflections` (it stays for `/translations` and `/tts`).
- **BREAKING (request):** `{query, lang, provider, pos?}` — `word` is renamed
  `query`, like every other kind. The caller sends the note text as written.
- **Text parsing in smia:** parentheses ignored (`ta (på)` → `ta`); `å …`
  → verb; `en/ei/et …` → noun + gender; a trailing particle or `seg`
  (`stille om`, `glede seg`) → verb, the particle carried through every
  form; a multi-word headword the provider has (`ta opp`) is used as is.
- **BREAKING (response):** `{provider, detected:{pos, lemma},
  candidates:[…]}`, ranked by the PoS/gender/lemma ladder (IF3). The first
  candidate is the one to take. *(Amended 2026-12-06: `detected.gender` is
  removed — a noun's `detected.lemma` carries its article.)*
- **One candidate per lemma × PoS × gender class** (`en` and `ei` one
  class, `et` another); spelling variants joined `/` in one slot, et/en-form
  first; `lemma` = the base form (infinitive without `å`, positiv,
  article + indefinite singular).
- **Verb shape grows** by perfektum partisipp (m/f, n, pl/def) and presens
  partisipp. Every PoS outside substantiv/verb/adjektiv/adverb returns an
  empty paradigm.
- **kaikki repaired:** tag mapping bugs (present participle in `presens`,
  definite forms in `flertall`/`superlativ`), `f or m` → `en/ei`, form-of
  entries redirected to their lemma.

Other kinds (`/translations`, `/tts`): walked in
`smia/openspec/changes/provider-contract-unify` (translations T1–T6,
ST1–ST4, LX1–LX4, MT1–MT4; tts X1–X3, DT1–DT5, KT1–KT4).

## Capabilities

### New Capabilities
- `candidate-contract`: the cross-kind conventions — one request vocabulary
  (`query`, `lang_from`/`lang_to`, no `gender` field), `pos` as a canonical
  list, gender display-only as an article, the ordering-only `pos` hint
  (not part of the cache identity), order as the only priority (no best
  flag), one separator rule, and a flat candidate list for every kind.

### Modified Capabilities
- `examples-api`: field rename, display-only metadata, kaikki ranking,
  full-text search and source repair.
- `ipa-api`: response grouped by six dialects, PoS hint and ordering, smia-side
  phrase assembly, unified notation, nst data completeness.
- `inflect-api`: `text` request field, text-based PoS/gender detection,
  `detected`, PoS/gender/lemma ranking, merged variants, extended verb
  shape, kaikki repairs, `dictcc_api` removed.

## Impact

- smia: `/examples` route and the kaikki examples adapter; a new full-text
  index over kaikki example texts; the response normaliser now works on `example`.
- stabbur (separate change, to be captured once the Examples type is fully
  walked, with a mockup): reads `example`, sends the note's `pos`, shows the
  display-only fields; examples Prefill picks the first N per type with
  per-type on/off + count in settings; **every** `type: expression` row,
  from any provider, gets a "new expression note" button (operator,
  2026-12-02) creating a separate expression note with text = the
  expression and examples = its `expression_examples` (empty when the
  provider has none); Prefill takes the first suitable candidate of each kind (no `best`, X1 amended).
- hover-translate: unaffected (does not call `/examples`).

/ipa impact:

- `smia/routes/ipa.py`, `smia/adapters/nst.py`, `smia/scripts/import_nst.py`, a new
  alembic migration (nst columns), and `smia/adapters/_nofabet_conversion.py`
  (length derivation).
- Every other `/ipa` adapter must emit the grouped shape. Its notation mapping is
  specified when that provider is designed.
- Callers: stabbur only (`stabbur/openspec/changes/smia-pure-client`). hover-translate
  does not call `/ipa` (D146).
- The device plane is untouched.
- **Operator, one-time:** re-run the nst import on the VPS. `nb_uttale_leksika.zip`
  is present there and stays out of git (165 MB is over GitHub's 100 MB limit, and
  `smia/.gitignore` already excludes it).
- Amends the smia-local rule in `smia/CLAUDE.md`, "the ordering is the caller's".
  The new rule: smia orders by the caller's PoS hint and never filters.

/inflections impact:

- `smia/routes` (the `/inflections` request/response), `smia/adapters/ordbank.py`,
  `smia/adapters/kaikki.py`, `smia/norwegian.py` (text parsing), and the
  `dictcc_api` inflections registration (removed; the translations and tts
  adapters in the same module stay).
- Callers: stabbur only (`stabbur/openspec/changes/stabbur-inflections`).
  Mjølnir's builder reads only the four existing verb keys by name
  (`mjolnir/builder/src/projector.js:71`), so the new participle keys are
  stored and shown in stabbur but not projected onto cards. That is a later
  Mjølnir change, outside this package.
- `/inflections` lookup-cache rows written before this change must not be
  served (new request field, new shape, new ranking). The builder invalidates
  them the same way as `/examples` (tier-2).
