## Why

`smia-provider-unification` (P1–P6) unified `/ipa`. Its own operator review
(batch `shadow-smia-pronunciation`, package *smia afterfixes /ipa*,
2026-12-08) found what the response still gets wrong **before** stabbur
builds on it. Every finding below was reproduced against the dev stack.

- **A phrase asserts a toneme that only holds in isolation.** `ta opp`
  returns `'tɑː 'ɔpː` — two primary marks, each the word's citation accent.
  Real Norwegian puts one accent on the verb+particle unit. NST holds **zero
  multiword entries**, so *every* phrasal verb goes through smia's own
  assembly and inherits this. `ta opp` and `ta (på)` come back nearly
  identical, erasing exactly the particle/preposition distinction the
  operator relies on.
- **An assembled phrase carries no `pos` at all.** `_assemble` never sets it,
  so every phrasal verb answers without a part of speech, while every
  single word carries one.
- **The `pos` hint is applied to every word of a phrase, not to the head.**
  `glede seg` with `pos:"verb"` picks NST's *verb* row for `seg` (`'seːg`)
  instead of its *pronoun* row (`'sæɪ`) — wrong word, wrong stress.
- **~58 000 proper-name rows silently lose their part of speech.** NST tags
  them `PM|person|SUR`, `PM|place|GEO`, `PM|group|COM`, `PM||UNS`; `_NST_POS`
  only knows the bare `PM`, so the lookup misses every time.
- **`'` / `"` are a poor notation.** `"` needs JSON-escaping in every payload
  (`\"vɑnːət`) and `'` reads as an apostrophe. `¹`/`²` is the Norwegian
  dictionary convention and is plain UTF-8.
- `tokens` duplicates the joined `ipa` and is unused by stabbur.

stabbur's `/ipa` consumer (`stabbur-ipa-dialects`) hasn't been built, so the
contract can still change cheaply.

## What Changes

- **BREAKING** the tone marks become `¹` (toneme 1) and `²` (toneme 2),
  replacing `'` and `"`. `ˈ` (stressed, tone unknown) and `ˌ` (secondary
  stress) are unchanged. Placement is unchanged: immediately before the
  stressed syllable. `POST /ipa/normalize` emits the new marks.
- **BREAKING** `tokens` is removed from every candidate. `partial` stays.
- **NEW** an assembled phrase carries a **computed phrase accent** instead of
  per-word citation marks, chosen per dialect:
  - `standard`, `east`, `central` — *samansetjingsaksent*: `²` on the head
    verb, every following word deaccented;
  - `west`, `southwest`, `north` — *partikkelaksent*: head deaccented, `ˈ`
    on the particle.
- **NEW** an assembled phrase carries `pos`: the head word's `pos`, narrowed
  to the request hint when one was given.
- The request `pos` hint applies to the **head only**. Particles and
  complements are picked hint-free.
- A parenthesised complement is **dropped** from the transcription entirely;
  `å` and a leading article are dropped. Only the head and its particle are
  transcribed. One rule, no dependence on whether a whole-phrase lookup hit.
- NST part of speech is read as `raw.split("|")[0]`, so every `PM` subtype
  maps to `egennavn`.
- Unchanged, deliberately: `¹` on a monosyllable (NOFABET's `1` is correct —
  accent 2 cannot be realised without a post-stress syllable, and the
  apocope dialects' circumflex means a monosyllabic `²` is real data);
  no compound decomposition; single-provider with an empty answer when the
  provider has nothing; all three `tanken` candidates returned as they are.

## Capabilities

### Modified Capabilities
- `ipa-api`: notation marks, phrase accent, phrase `pos`, hint scope,
  complement handling, `tokens` removal.
- `candidate-contract`: the `/ipa` phrase candidate's `pos` source.

## Impact

- smia: `ipa_notation.py` (marks, `normalise`, `unstress`), `routes/ipa.py`
  (`_segments`, `_assemble`, `_pick_for_dialect`, `_resolve`),
  `adapters/nst.py` (`_pos_list`), `adapters/_nofabet_conversion.py`
  (`NOFABET_TO_IPA_MAP`), `/ipa` cache rows (invalidated once more),
  `docs/06-smia.md`'s `/ipa` shape.
- **stabbur:** the queued, unbuilt `stabbur-ipa-dialects` (package *smia
  provider data, PoS ownership & responses*) must be amended to this
  contract — no `tokens`, `¹`/`²` marks, `pos` on phrase candidates —
  before it builds. **This change does not make that amendment** (operator:
  smia only, 2026-12-08); nothing under `stabbur/` is edited here. The owed
  work is listed in the batch's OPERATOR-CHECKLIST.md.
- `hover-translate` does not call `/ipa`.
- No device-plane surface is touched (`docs/11`).
