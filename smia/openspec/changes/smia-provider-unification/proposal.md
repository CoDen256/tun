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
naming its own best pick.

## What Changes

Cross-type contract (decided 2026-12-01, applies to every kind as it is walked):

- Every candidate MAY carry a structured `pos` in stabbur's canonical
  Norwegian vocabulary (`substantiv`, `adjektiv`, `verb`, `adverb`,
  `preposisjon`, `konjunksjon`); absent when unknown or outside it.
- Requests MAY carry an optional `pos` hint. It **orders, never filters**:
  the same candidates come back with or without it. This amends
  `smia/CLAUDE.md`'s "ordering is the caller's" rule; "never a filter" stands.
- Each response flags **smia's best pick** (`best: true` on at most one
  candidate), so the caller takes it instead of guessing — except
  `/examples`, where stabbur picks the first N per example type.

`/examples` (decided 2026-12-01):

- **BREAKING** the candidate field `text` is renamed `example`, for all five
  providers. Only stabbur's enrichment panel consumes `/examples`.
- Candidates gain display-only `translation?`, `pos?`, `sense?`,
  `expression_examples?` and a required `type` from one shared vocabulary —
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
- Every examples provider answers an inflected query (kaikki newly).

Other kinds (`/ipa`, `/translations`, `/tts`, `/inflections`): *still to be walked.*

## Capabilities

### New Capabilities
- `candidate-contract`: the cross-kind candidate conventions — canonical
  `pos`, the ordering-only `pos` hint, and the best-pick flag.

### Modified Capabilities
- `examples-api`: field rename, display-only metadata, kaikki ranking,
  full-text search and source repair.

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
  provider has none); Prefill takes `best` for the other kinds.
- hover-translate: unaffected (does not call `/examples`).
