# Proposal

Package `smia dictionary adapter fixes` of batch `stabbur-ui-review`
(`batches/stabbur-ui-review/manifest.md`). This proposal grows item by item as
the design session locks them in; each locked item has a section in
`design.md` (DA*n*) and criteria in `acceptance.md`.

## Why

The operator's live review of `stabbur-senses-model` found the dictionary
adapters misreading their sources: verb senses that need a preposition and an
object come out as stand-alone expressions instead of senses of the verb, and
ordbokene's "Se: …" cross-reference leaks into a sense as a fake label. Every
one of these reaches stabbur's suggestion sheets as a wrong suggestion the
operator has to fix by hand.

## What Changes

- **DA1: dict.cc complement senses.** A dict.cc entry written
  `å <headword> [preposition] noe|noen|noe/noen|noen/noe` is now a **sense of
  the headword** on `/definitions`, with `complement` = everything after the
  headword (`over noen/noe`, `noe`), and is no longer an `/expressions`
  candidate. A particle that can only be an adverb (`opp`, `ned`, `fram`, …)
  marks a different verb: `å stille opp noe` stays an expression of `stille`,
  and becomes a `complement: "noe"` sense when `stille opp` itself is the
  query. Senses whose `en`/`de` definition is the same and whose complements
  differ only by `noe` vs `noen` merge into one, complement `… noe/noen`.
- **DA1: ordbokene `Se:` leak.** On `/definitions`, a "Se: …" explanation is
  navigation and is dropped, as `/expressions` already does. `banne på`, which
  ordbokene files as a sub-article with no preposition mark, **stays** an
  `/expressions` candidate: an accepted limitation of ordbokene's data, not
  something smia guesses around.
- **DA2: ordbokene "brukt som".** Every spelling of the PoS-switch note
  (`brukt som adverb`, `…;`, `…: <own text>`, `adv`) moves its examples to
  the named PoS's candidate. The note's own text, when there is any, becomes
  the definition. The note itself never shows. ordbokene `relation`
  placeholders are no longer dropped: `el` becomes `/` with no spaces
  (`motsi/spotte`).
- **DA3: dict.cc gloss rule.** `uvanlig` is no longer a context word, and a
  gloss may be up to five words (was three): `svær [uvanlig]` and
  `et syn [evne til å se]` become senses instead of labels.
- **DA4: dict.cc `<…>` marks.** `<Au>`, `<FN>` and similar marks are
  annotation groups like `{…}`/`[…]`, removed from text and transcripts and
  kept as a label. `gull` then answers definitions, its two recordings are
  two exact candidates with their own audio, and `gull <Au>` is no longer an
  expression of `gull`.
- **DA5: no German gender marks.** No dict.cc output in any language carries a
  `{…}` gender mark (`Typ {m}` is always `Typ`), including marks nested inside
  `[…]` brackets, which are now stripped before the gloss test. Notes already
  stored in stabbur are cleaned by a separate package of the batch
  (`stabbur stored gender-mark cleanup`).

## Capabilities

### New Capabilities
- none

### Modified Capabilities
- `definitions-api`: dict.cc's exact-headword rule admits complement entries; a complement may come from dict.cc's object slot; items merge across a `noe`/`noen` complement difference; ordbokene drops "Se:" explanations; every spelling of the `brukt som <pos>` note is a PoS switch; relation placeholders expand; dict.cc `<…>` marks are annotation groups; dict.cc output carries no `{…}` gender mark; a dict.cc gloss may be up to five words and `uvanlig` is not a context word.
- `expressions-api`: dict.cc complement entries of the headword are no longer expression candidates; `<…>` marks are annotation groups.
- `tts-api`: dict.cc `<…>` marks are annotation groups, so `gull <Au>` recordings are exact matches.

## Impact

- `smia/adapters/_dictcc_terms.py` (definition and expression builders),
  `smia/senses.py` (merge rule), `smia/adapters/ordbokene_definitions.py`,
  `smia/adapters/_ordbokene.py`, `smia/adapters/dictcc_api.py` (`/tts`).
- Cached `/definitions` and `/expressions` answers of dict.cc and ordbokene are
  stale after deploy. They must be invalidated so they are not served forever.
- stabbur already stores `complement` per sense (D172), so it needs no change.
  These senses simply appear in its definitions sheet.
- No device-plane contact. No ADR conflict: D171's item shape already has
  `complement`. This change widens where a complement may come from.
