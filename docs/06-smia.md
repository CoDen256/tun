# smia — the linguistics service

*Smia* = "the forge". One service for everything that turns raw text/audio into
enriched linguistic data. All five operations share one shape: **input in →
one provider called → cached → enriched out.**

> **Updated by `smia-service-foundation` (2026-10-21):** this doc originally
> described every endpoint as a "provider chain with fallback" (try provider A,
> fall back to B on failure). That model is gone — see D-S1 below. It also
> undersold the real provider landscape once `providers/`'s downloaded data was
> inspected (richer than naob/Forvo/piper); see D-S7 for the finalized lists.

It also removes duplicated provider code: translators currently live inside
hover-translate's content script, STT config inside phonexa's Shadowing page.

## Endpoints

Every endpoint is REST-ified around a content-addressed resource: `POST
/<kind>` creates-or-fetches (idempotent, id = `sha256(kind, provider, input)`),
`GET /<kind>/{id}` fetches without recomputation. The caller **names exactly
one provider per call** — no chain, no fallback, no fan-out (D-S1). `provider`
is required whenever a kind has 2+ providers configured, optional (defaulted)
when it has exactly one.

> **Updated by `provider-contract-unify` + `smia-provider-unification`
> (2026-12-06), BREAKING:** every kind now shares one request vocabulary
> (`query`, and `lang_from`/`lang_to` on `/translations` and
> `/definitions`); no kind accepts a
> `gender` field; every candidate carries `pos` as a list of the thirteen
> canonical values; gender is display-only and spelled as a list of
> articles; and
> `/ipa` answers one flat candidate list. The old names are **rejected**, not
> aliased.
>
> **Updated by `senses-and-expressions` (2026-12-09), BREAKING:** `/examples`
> is **removed** (usage examples now sit inside the sense they illustrate on
> `/definitions`; fixed expressions moved to the new `/expressions` kind;
> quotations and corpus sentences are dropped, and `tatoeba`/`leipzig` left
> smia with their data). A `/definitions` candidate is one `(entry, pos,
> gender)` group holding sense items. `/definitions` and `/expressions` take
> `lang` (the language of `query`, `nb` only) instead of `lang_from`/`lang_to`,
> which are refused with a 400 naming the retired field.

### The cross-kind contract

- **One request vocabulary.** The identifying field is `query` on every kind.
  `/translations` names its languages `lang_from`/`lang_to`. Every other kind
  takes a single `lang` — on `/definitions` and `/expressions` it is the
  language of `query` and a provider returns every target language it holds
  (`senses-and-expressions` SE14; `lang_from`/`lang_to` there are a 400).
  `text`, `word`, `from` and `to` are gone.
- **`pos` orders, never filters.** Every kind accepts an optional `pos` (one
  of the thirteen values, or a list of them) — the one exception being
  `/translations`, which rejects it (`definitions-split` DF10). The same candidates come back
  with or without it; only the order changes. It is applied **after the cache
  read**, so it is never part of a request's cache identity and a different
  hint never re-hits the provider.
- **No `gender` request field.** A gender hint is the **article inside
  `query`** (`en fyr`, `ei bok`, `et lys`), which smia reads and strips.
- **`pos` is a list** on every candidate of every kind — a list even when it
  holds one value — and is omitted entirely (never `[]`) when the provider
  attributes none. The thirteen values: `substantiv`, `verb`, `adjektiv`,
  `adverb`, `preposisjon`, `konjunksjon`, `subjunksjon`, `pronomen`,
  `determinativ`, `interjeksjon`, `egennavn`, `tallord`, `uttrykk`.
  *(Exceptions: `/inflections`, `/definitions` and `/expressions` carry a
  **scalar** `pos` — one candidate there is one part-of-speech reading.)*
- **Gender is a list of articles** — each element one of `en`, `ei`, `et`,
  `en/ei` — and display-only; callers join it with ` / ` to show it.
  `m`/`f`/`n`/`m/f` appears in no response, and neither does a pre-joined
  string such as `"en / et"`: the list shape is the same one `pos` uses, so
  no caller branches on the shape. *(Amended 2026-12-06 from "an article":
  one answer can serve several entries, and a joined string is outside the
  article vocabulary, so no article hint could ever match it.)*
  *(Exception since `senses-and-expressions` SE2: a `/definitions`
  candidate is one `(entry, pos, gender)` group, so its `gender` is ONE
  article string.)*
- **The order is the pick.** No candidate carries `best` or `pick`. On
  `/definitions` the candidates of one `pos` are contiguous and the caller
  takes the leading block (each candidate already one entry/PoS/gender); on `/tts` and `/ipa` the caller takes the first
  candidate. *(Was `/translations` and `(pos, gender)` until
  `definitions-split`: the providers that return several labelled
  candidates all moved to `/definitions`, where a merged candidate can
  carry two articles — so a gender-defined block is no longer
  well-formed.)*

| Endpoint | In | Out | Providers (no particular order — caller's choice) |
|---|---|---|---|
| `POST /inflections` | `{query, lang, provider, pos?}` | `{provider, detected: {pos?, lemma, article?, particle?, complement?}, candidates: [{headword, pos, paradigm}]}` *(reshaped by `inflections-afterfixes`, AF1-AF9)* — ranked by the PoS/gender/lemma ladder (the `pos` hint and the query's article only order); the first candidate is the one to take. `detected` is what the query TEXT says and nothing else (a parenthesised part is the `complement`, everything after the first word outside parentheses the `particle`; absent keys omitted). One candidate per lemma × PoS × gender class (`en`+`ei` merge, `et` apart), identical candidates collapsed; `pos` is a **scalar** and there is **no `gender`** (it lives in `paradigm.article`); `headword` is the citation form (`å kaste`, `å ta opp`, `en/ei bok`, `et hus`, `liten`). Paradigm slots come in a guaranteed canonical order (verb: `infinitiv, presens, preteritum, perfektum, presens_partisipp, perfektum_partisipp, …_nøytrum, …_flertall`); `infinitiv` carries `å`, `perfektum` carries `har`; a particle smia carries itself reaches only the four finite slots (no participles); spelling variants joined `/`, the et/en-form first | `ordbank` (Norsk Ordbank, local import, primary), `kaikki` (kaikki.org/Wiktionary `forms[]`, secondary). **dict.cc was dropped from this kind** |
| `POST /ipa` | `{query, lang, provider, pos?}` | `{provider, query, candidates: [{ipa, dialect, notation, pos?, place?, partial?}]}` — ONE flat list, in the fixed dialect order `standard, east, southwest, west, central, north`; a dialect with no transcription contributes no candidate and dialects are never merged. Inside a dialect: the `pos` hint, then phonetic before phonemic, then main before alternative, then region-wide before place-tagged. `notation` is `phonemic`/`phonetic`. Tone is `¹`/`²` **before the stressed syllable**, `ˈ` when the source marked stress without tone, `ˌ` for secondary stress — a monosyllable keeps its toneme (`ipa-afterfixes` PA1/PA2). A phrase is assembled in smia, per dialect, with the head + its particle only (`å`, the article and a parenthesised complement are absent) and **one computed phrase accent** per dialect, not a concatenation of citation accents; it carries the head's `pos` and **no `tokens`**; a gap is rendered `…` and the candidate flagged `partial`. `lemma` is a **rejected** request field | `nst` (NST NOFABET lexicon + the five spoken dialect lexica), `kaikki` (`sounds[]`). `ordbokene`, `lexin`, `ipadict` and `wikipron` are **no longer `/ipa` providers** |

**The `/ipa` phrase accent (`ipa-afterfixes` PA3) is a derived rule, not
provider data.** No `/ipa` provider holds a multiword Norwegian entry, so
every phrasal verb is assembled in smia. The accent follows the
lavtone/høytone split: `standard`/`east`/`central` get *samansetjingsaksent*
(`²` on the head, the particle deaccented — `ta opp` -> `²tɑː ɔpː`);
`west`/`southwest`/`north` get *partikkelaksent* (`ˈ` on the particle —
`tɑː ˈɔpː`). A reflexive (`seg`) is never the accent bearer. Sources are
named in `smia/ipa_dialects.py`.

| `POST /ipa/normalize` | `{ipa}` | `{ipa}` — the same notation normaliser the adapters run, for migrating stored IPA. No provider, no cache | — |
| `POST /tts` | `{query, lang, provider, pos?}` | `{provider, candidates: [{sha256?, audio?, source, transcript, dialect?, place?, voice?, pos?, senses?}]}` *(reshaped by `tts-afterfixes`, TA1-TA14)* — `/tts` means **audio bytes exist**; `source` is `"human"` on every candidate. `transcript` is the text the recording speaks and is **always present** (it replaced `context`); there is **no `gender`** field (it is readable from `senses`' `{article}` marks and from `transcript`) and no singular `sense`. `senses` is a list of dict.cc's own notation, one member per distinct gender, `[sense / sense] {article}` — register labels dropped, omitted entirely when empty. Matching is **containment**: a recording whose transcript contains the query's headword (`å` and a leading article ignored, a particle **not**) is offered, a **subset** never is. An **exact** match carries `sha256` (audio fetched); a **superset** carries `audio: true` and no `sha256` — listed, never downloaded. Candidates are ordered `pos` → headword → gender, the `pos` hint backed by the one the query text asserts (`å stille` is a verb); ordering never withholds. `lemma` is a **rejected** request field | `pygmalion` (local human recordings; `dialect`+`place` from the SAME table `/ipa` uses, every take kept in the fixed dialect order, no `voice` — the corpus names no speaker), `kaikki` (one candidate per distinct recording url), `dictcc_api` (`voice` = the contributor; its dialect comes from the operator's `speaker_dialect` assignment and is absent until one is made). **`forvo`/`filmot` are no longer `/tts` providers** — see `POST /links` |
| `POST /links` | `{query, lang}` — **the one kind that takes no `provider`** | `{query, links: [{provider, url}]}` for **every** link provider at once: places for a human to open, not an answer to choose between (`tts-afterfixes` TA13). No network call — the URL is a pure function of `(query, lang)` — and cached like any other kind | `forvo`, `filmot` (neither has a free API and that is permanent, D-T3) |
| `POST /stt` | audio body (multipart) + `{provider}` (always required, even with one configured) | `{provider, text}` | `hf_whisper` (Hugging Face Inference, whisper; cloud-only), `elevenlabs` |
| `POST /translations` | `{query, lang_from, lang_to, provider}` | `{provider, candidates: [{text}]}` — exactly one candidate whose **only** key is `text` *(reduced by `definitions-split` DF10)*. No `context` (the required top-level `provider` already names the engine) and **no `pos` request field** (with one candidate there is nothing to order — a request carrying one is a 400) | `google`/`bing`/`deepl`. Machine translation only: this is the kind that takes arbitrary text |
| `POST /definitions` | `{query, lang?, provider, pos?, limit?}` (`lang` defaults to `nb`, the only value supported; `lang_from`/`lang_to` → 400 naming the retired field) | `{provider, headword, candidates: [{entry, pos?, gender?, definitions: [{definition?: {nb?: [str], en?: [str], de?: [str]}, complement?, labels?, examples?: [{nb, en?, de?}]}]}]}` *(reshaped by `senses-and-expressions` SE2, replacing `definitions-split` DF3's `{entry, definition, pos, senses}`; each `definition[lang]` a non-empty list since `sense-synonym-lists` SY1, D173)* — a candidate is one `(entry, pos, gender)` group, the shape of a stabbur note; an **item is one sense**: its explanation keyed by language, each value a list of synonyms/explanations in source order with no case-insensitive duplicate (a provider fills only the languages it holds), the preposition it requires where the source marks one (`complement`, LEXIN's `stille opp (for)` only), plain `labels` (register, domain, grammar, dict.cc subject tags — no brackets), and the examples that illustrate exactly that sense. `gender` is a **scalar** article on nouns. Absent fields are omitted, never empty; text is the source's own (no capital, no added dot). Within a candidate, items sharing a definition value in one language merge (values the union, as a list, never joined, SY2; labels and examples unioned; SE17), except ordbokene's, which never merge (D178). lexin and kaikki additionally split a definition value on top-level `,`/`;` outside `( )`/`[ ]` (SY3), ordbokene on `;` only (D178); dict.cc and google never split — they emit the list they already hold. Ordering: the `pos` hint (or the text's own PoS signal), then the query's article within a `pos` block, then provider order; `pos` blocks contiguous; `limit` caps after ordering, outside the cache identity | `ordbokene` (`nb` explanations; one item per definition node with its own explanation and its direct examples; `… :` prefixes and `brukt som adverb` notes stay in the text, in the article's own PoS, with no `labels`; `jamfør …`/`til forskjell fra …` parts dropped, D178; homographs share a candidate; exact headword, sub-articles go to `/expressions`), `lexin` (`nb`; one item per entry, grouped; `(om tid:)` and `grm` notes are labels; never split on "brukes også som adverb"), `kaikki` (`en` glosses per sense with kaikki's aligned example translations; `form-of` senses and quotations dropped; exact word), `dictcc_api`/`dictcc_static` (`en` AND `de`; a `[…]` gloss is a definition value — Norwegian side → `nb`, target side → its language — and context stays a label; one `{en, de}` item when the candidate has exactly one word in each language; items sharing a value merge; exact headword), `google` (two calls, `en` and `de`: dictionary words labelled `← reverse`, Norwegian synonym groups as `nb` items labelled `synonym`; no gender, no examples) |
| `POST /expressions` | `{query, lang?, provider, pos?, limit?}` (as `/definitions`) | `{provider, headword, candidates: [{expression, pos?, audio?, definitions?: [item]}]}` *(new, `senses-and-expressions` SE4)* — the fixed expressions, idioms, related entries and compounds a dictionary prints for the word: suggestions for OTHER notes, never attached to the word's own senses. Items have exactly the `/definitions` item shape; a candidate with none (a bare compound) has no `definitions` key. `pos` only on a related entry with its own word class (idioms and sub-articles carry none). `audio: true` = a human recording exists through `/tts` with the same provider; nothing is downloaded here. Ordering: PoS tier (hint match → no `pos` → other `pos`; inert without a hint), gender, richness (examples → definitions only → bare), fewer words beyond the headword, source order; never filters; `limit` after ordering | `ordbokene` (every `sub_article` of the word's own articles, `[a\|b]` written `a/b`, "Se: …" dropped), `lexin` (related entries with their own `pos` and complement, idioms split at the final parenthesised group, compounds bare; LEXIN's first 10 entries only), `kaikki` (the word's own `derived` terms — multi-word ones filled from their own entries, compounds bare; a candidate must contain the headword or an inflected form of it, case-insensitively, as a word or inside a compound, or it is dropped, and text from ` = ` onward is removed, `sense-synonym-lists` SY4 — kaikki's raw `derived` lists mix in stray English glosses that fail this test), `dictcc_api`/`dictcc_static` (multi-word entries containing the headword as whole words, written as dict.cc writes them, one item merging `en`+`de`; `audio` from the API only) |
| ~~`POST /examples`~~ | — | **Removed by `senses-and-expressions` SE1 (2026-12-09).** Usage examples are on `/definitions` items; fixed expressions are `/expressions`; quotations and corpus sentences are dropped, and `tatoeba`/`leipzig` were removed with their tables. A sentence kind with no sense field (`/sentences`) is the stated path back if one is ever needed | — |
| `GET /providers` | — | full catalog, all kinds, plus a `counts` map (kind -> {provider: row count}) for providers backed by a local imported table | — |
| `GET /health` | — | per-provider last-success/last-failure/quota (informational only — never changes routing) | — |
| `GET /` | — | provider health, cache hit rate, manual try-it (bypasses cache) | — |

The response always records **which provider answered**, because quality
varies a lot — this is now a required top-level `provider` field on every
response, not an aside.

## Design rules

- **No endpoint picks a winner among providers.** The caller names one
  provider; smia calls it, cache-first, and returns exactly what it got —
  including its failure, with no retry against a different provider (D-S1).
- **Candidates, not a single winner, wherever a provider's own data is
  inherently multi-valued** — not just `/inflections`' long-standing
  ambiguity (`skinner` = verb *or* noun plural), but also `/ipa` (a provider
  can hold several dialect/variety pronunciations) and `/tts` (several
  recordings/speakers).
- **Provider sets are declarative config**, not code paths — adding a
  provider is a new adapter module + a registry call, never a branch in the
  request-handling code (see smia's own `registry.py`/`adapters/`).
- **Everything is cached** on `(kind, provider, sha256(input))`.
- **`/tts`'s audio cache is smia's own, private, content-addressed, and NOT
  canonical** — distinct from any shared blob store. Callers (e.g. stabbur)
  that need durable audio copy bytes into their own storage.
- STT is cloud-only; the interface stays open for a local backend later (D17).

## Translation in the extension: smia-primary, not fast-then-enrich

**Correction (D146): this section previously described a design that
`smia-translation-and-stabbur-capture` built differently. D32 is narrowed,
not deleted** — the "extension keeps working when the server is down"
property it names survives, but the mechanism is not "render fast-local
first, then async-enrich from smia." As actually built:

```
hover → fan out POST smia /translations, one call per configured
        (provider, targetLanguage) pair — NOT "GET /translations", and
        NOT a single combined call
      → each cell paints independently as its own request resolves
        (no Promise.all; a skeleton until then)
save  → the capture/note carries whatever translations were obtained,
        exactly as before
```

smia is the **primary** path, not an "enrichment" layered on top of a fast
local tier — there is no always-shown fast-local tooltip underneath it.
The local Google translator survives only as a **transport-failure
fallback** (smia unreachable, timeout, or 5xx) — never shown alongside a
successful smia answer, and never substituted for a provider's genuinely
empty result. `/ipa` and "already in your deck?" enrichment are explicitly
out of scope for the extension (the design's Non-Goals) — those stay
stabbur's editor's job, not hover-translate's.

This still resolves the "extension depends on the server for its core
feature" problem D32 names, by a different route: a transport failure
degrades to the local fallback rather than a blank tooltip. What it does
**not** preserve is instant-first-paint on every hover — with no
prefetch, an uncached word's first hover costs a real round trip to the
VPS per configured provider×language cell. That trade-off is deliberate
(`autoPause` is what makes it tolerable) and logged as an explicit risk,
not a silently dropped requirement.
