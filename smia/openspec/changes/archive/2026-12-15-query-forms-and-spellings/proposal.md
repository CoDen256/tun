# Proposal

smia half of package `additional features`, batch `stabbur-ui-review`
(design session 2026-12-15). The change grows item by item as the operator
locks each one in. The stabbur half is `stabbur/openspec/changes/notes-additional-features`.

## Why

QF1. `en/ei utfordring` gets no dict.cc answer. smia's query parsing knows
only the bare articles `en`/`ei`/`et` and the one slash form `en/ei`, and
the variant list that dict.cc searches never strips even that. `ei/en
utfordring` is read as a verb `ei/en` with a particle. forvo and filmot get
the raw query, so their links search `en/ei utfordring` and `å komme`
verbatim. The article is a gender hint for ordering. It was never meant to
be part of the lookup.

QF2. dict.cc writes an optional complement in parentheses after the
headword (`å ta farvel (med noen/noe)`, `å forsone seg (med noen/noe)`,
`å holde tett (med noe)`). The exact-headword match removes every
parenthesized group, so that sense lands with no complement at all.

QF3. The IPA standard (`ipa-afterfixes` P4) keeps `ˈ` as "stressed, tone
unknown", so `/ˈkɑːlv/` normalizes to `ˈkɑːlv`. The operator expects `¹kɑːlv`:
a single syllable outside the circumflex, which sources always mark, is
toneme 1. stabbur's retrospective IPA cleanup (`notes-additional-features`
NA2) runs through `/ipa/normalize`, so the standard has to say so first.

QF4. stabbur gains alternative spellings on word notes
(`notes-additional-features` NA5). smia can tell real spelling variants
apart: ordbokene files `lyve`, `juge`, `ljuge`, `lyge` as lemmas of ONE
article, and `skåre`, `score` likewise. smia does not report them today.

## What Changes

- **QF1:** Every slash combination of `en`/`ei`/`et` (`en/ei`, `ei/en`,
  `en/et`, `et/en`, `ei/et`, `en/ei/et`, …) is an article, as the bare
  articles are. It is stripped for the lookup and kept as the gender hint.
  dict.cc searches the stripped form as well. forvo and filmot build their
  links from the bare form: no article, no `å`, no parenthesized complement.
  Every other `/definitions`, `/expressions`, `/tts` and `/ipa` provider is
  checked for the same gap.

- **QF2:** A parenthesized group right after the headword that is a
  complement tail by AF4's rule becomes the item's `complement`, written with
  its parentheses (`(med noen/noe)`), on `/definitions` and `/expressions`.
- **QF3:** A one-word, one-nucleus transcription with no `¹`/`²` gets `¹`
  (`/ˈkɑːlv/` → `¹kɑːlv`). An explicit `¹`/`²` is never changed, and
  multi-word transcriptions are untouched. Applies to every `/ipa` provider
  and `/ipa/normalize`. D174.
- **QF4:** ordbokene `/definitions` candidates carry `variants`, the other
  lemmas of the same article. Ordbank `/inflections` gets the same field
  only if Ordbank links spelling variants.

## Capabilities

### New Capabilities
- none

### Modified Capabilities
- `norwegian-input`: slash-joined articles are articles.
- `links-api`: link providers receive the bare form.
- `ipa-api`: a toneless monosyllable carries `¹`.
- `definitions-api`: ordbokene candidates carry `variants`.
- `definitions-api`: an optional parenthesized complement tail is kept as the item's complement.

## Impact

`smia/norwegian.py`, `adapters/dictcc_api.py`, `adapters/dictcc_static.py`,
`adapters/manual_link.py`, and any other adapter the audit finds. Cached
answers for queries that start with a slash article are stale, so a scoped
cache purge on deploy is needed (the builder decides how). No stabbur change
for QF1. QF3 also touches `smia/ipa_notation.py`, and smia's `/ipa` cache is purged
on deploy. stabbur's NA2 cleanup needs QF3 deployed first.
