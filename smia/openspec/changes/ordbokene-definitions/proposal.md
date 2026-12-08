## Why

`definitions-split` gave the ecosystem a dictionary-lookup kind and put four
providers behind it. Exactly one of them — `lexin` — returns a definition in
the lexicographic sense on `nb→nb`; for `dictcc` and `google` a `definition`
is a target-language equivalent (DF2's recorded limitation). So the one pair
that matters most for a Norwegian learner reading a Norwegian text is served
by a single source.

ordbokene (Bokmålsordboka, `ord.uib.no`) is the obvious second, and smia
already talks to it: `adapters/ordbokene_examples.py` walks the very same
article JSON for `/examples`. What that adapter harvests is the `example`
nodes; what it walks **past** on the way is the `explanation` nodes — which
are the definitions. The data is already being fetched and discarded.

Its structure also happens to be the exact shape `/definitions` asks for.
Verified live against `ord.uib.no` (2026-12-08):

- **one `bruk` is one candidate.** An article's numbered senses are
  `definition` nodes; `stille` (verb, hgno 4) holds three, in the order the
  ordbokene web page numbers them 1., 2., 3.
- **`pos` comes free**, as a scalar, from `lemmas[].paradigm_info[].tags[0]`
  (`VERB`, `NOUN`, `ADJ`) — `_article_pos` already reads it.
- **the article comes free** from the same tags' gender: `["NOUN","Masc"]` →
  `{en}`, `Fem` → `{ei}`, `Neuter` → `{et}`, and a lemma carrying both a
  `Fem` and a `Masc` paradigm (`bok`) → `{en/ei}` — already the vocabulary
  `definitions-split` DF5 fixed.

Because `pos` is a scalar and the gender lands in `senses` as `{article}`,
`order_definitions_payload` orders ordbokene's candidates with **no new
ordering code** — `et fyr` answers *lighthouse* first for the same reason it
does on dict.cc.

The one genuinely new question — what belongs in the `[…]` label bracket —
ordbokene answers itself. `GET /bm/concepts.json` is a 424-entry table of its
own abbreviations, each carrying a `class`. Two of those classes are exactly
what dict.cc's subject tags and LEXIN's register note are:

| class | n | examples | role |
|---|---|---|---|
| `domain` | 57 | `i anatomi`, `i botanikk`, `i fysikk`, `i sjøfart` | **label** — dict.cc's `[naut.]`, `[gastr.]` |
| `rhetoric` | 9 | `i overført betydning`, `nedsettende`, `ironisk`, `spøkefullt` | **label** — LEXIN's `[uformelt]` |
| `relation` | 28 | `eller`, `jamfør`, `motsatt` | inline connector, stays in the text |
| `grammar` | 57 | `adverb`, `subjekt`, `forsterkende` | the PoS-switch note O3 already strips |
| `null` | 57 | `særlig`, `eller lignende`, `for eksempel` | inline |
| `language` | 206 | `lat.`, `gr.` | etymology only, never in a definition |

So the label rule is read off the provider's own taxonomy rather than
invented, and no hand-maintained abbreviation table is introduced.

This change also fixes a defect it uncovers. `ordbokene_examples.py` resolves
entity placeholders from a hand-written 12-entry map covering only the
part-of-speech ids, **falling back to the raw id on a miss**. Live, `/examples`
therefore emits `t_forsk_f` and `e_l` as literal strings inside `sense` text.
`concepts.json` supersedes that map for both adapters.

## What Changes

- **ADDED** `ordbokene` registers as a `/definitions` provider on the
  **`nb→nb` pair only**. Any other pair is the ordinary unsupported-pair
  error, as `lexin` does since LX1. No nynorsk: `dict=nn` works upstream and
  is deliberately out of scope — this change adds no `nn` pair to any kind.
- **ADDED** one candidate per definition node that carries explanations of its
  own. A node with none (ordbokene's wrapper nodes) is recursed into, not
  emitted. This single rule covers every article shape observed: the wrapper
  form (`stille` verb), the flat form (`fyr¹`), and the nested
  `sub_definition` form.
- **ADDED** `definition` is that node's explanations joined `; `, each with
  its `$` placeholders resolved. A cross-reference placeholder resolves to the
  **lemma alone**: the homograph index and definition order that ordbokene's
  web page renders as `stanse (2II, 2)` are separate JSON fields and are
  dropped, as `lexin` drops LEXIN's `hom-N`/`pol-N` bookkeeping.
- **ADDED** `entry` is the article's lemma as written; `pos` the scalar
  canonical value from the paradigm tags; `senses` a single
  `[labels] {article}` member.
- **ADDED** a `[…]` label is either an entity of class `domain` or `rhetoric`,
  or the explanation's leading `… :` prefix (`om farge`, `i spill`,
  `med person eller vesen som subjekt`), each kept in ordbokene's own wording.
- **ADDED** a definition whose explanation is *only* a cross-reference is
  **kept**, not dropped: resolved, `fyr²` yields the definitions `ild`,
  `fyrrom` and `fyringsanlegg`, which are three real readings of the word.
  (`/examples` drops those nodes because they carry no example; `/definitions`
  is where they are the answer.)
- **ADDED** exact headword match, after `parse_query` and `provider_headword`
  with parenthesised groups removed — the `lexin` LX2/DF7 rule, not `/tts`'s
  containment. ordbokene resolves inflection upstream, so `w=fyr` also returns
  the article for `fyre` and `w=stille` the article for `still`; both are
  dropped. A homograph (`fyr¹`, `fyr²`, `fyr³`) **is** an exact match and all
  of them contribute.
- **ADDED** `sub_article` nodes (`ta fyr`, `i fyr og flamme`) contribute **no**
  candidate: they are supersets of the headword, which DF6 forbids. They stay
  where they already are, as `/examples` expression candidates.
- **MODIFIED** entity placeholder expansion moves to a shared resolver backed
  by `concepts.json`, replacing `ordbokene_examples.py`'s 12-entry map. An id
  absent from the fetched table still falls back to the id itself — a visible
  gap, never a guess.

## Capabilities

### Modified Capabilities
- `definitions-api`: the `ordbokene` provider's rules — pair, headword match,
  what a candidate is, the definition text, labels and the article.
- `provider-catalog`: `ordbokene` appears under `definitions` as well as
  `examples`.
- `examples-api`: entity expansion comes from ordbokene's published concepts
  table rather than a hand-written map.

## Impact

- smia: a new `adapters/ordbokene_definitions.py`; a shared ordbokene helper
  module extracted from `adapters/ordbokene_examples.py` (the article fetch,
  `$` resolution, `_article_pos`, the PoS-switch regex, and the new concepts
  table); `adapters/__init__.py`; `adapters/ordbokene_examples.py` (entity
  expansion only — its example output is otherwise unchanged); tests;
  `smia/CLAUDE.md` and `docs/06-smia.md` provider lists.
- `/examples` output changes in one visible way: a sense that previously read
  `t_forsk_f` now reads `til forskjell fra`. No example text changes, no
  candidate appears or disappears, no ordering changes.
- Cached rows: none invalidated for `/definitions` (a new provider has no
  rows). Existing `examples`/`ordbokene` rows that embedded a raw entity id
  keep their stale text until re-looked-up — acceptable, and called out in the
  operator checklist.
- stabbur / hover-translate: none required. A new provider under an existing
  kind is additive; both discover it through `GET /providers`.
- Mjølnir: none. Device plane untouched.
- Builds on `definitions-split` (unarchived) — it amends that change's
  `definitions-api` capability by adding a provider, and conflicts with none
  of its requirements.
