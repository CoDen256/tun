## Why

smia returns each provider's data almost verbatim, and stabbur's `ui.js` compensates:
it strips notation, parses PoS out of context strings, orders by PoS, assembles
phrase IPA word by word and picks candidates during Prefill. Each provider's quirks
leak into the client. The operator's direction (batch `shadow-smia-pronunciation`,
package *smia provider data, PoS ownership & responses*) is that smia owns every
merge and ordering decision per type and provider, and stabbur becomes a pure UI
client that takes the first candidate of the group it prefers.

This change is built up type by type during the design session. **Captured so far:
`/ipa` (the type-wide contract) and the `nst` provider.** The remaining IPA providers
(kaikki, wikipron, ipadict, ordbokene, lexin), `/examples`, `/translations`, `/tts`,
and PoS on translations/TTS are appended as they are settled.

## What Changes

- **BREAKING (`/ipa` response shape):** `/ipa` answers with six fixed dialect groups
  (`standard`, `east`, `southwest`, `west`, `central`, `north`), always all six
  keys, never merged, in that order. The `mode` / `tokens` / `joined` shapes and the
  `variety` string are removed.
- `/ipa` accepts an optional `pos` hint. Each candidate carries a `pos` list in
  stabbur's Norwegian vocabulary. Inside a group, candidates are ordered with
  PoS-matching ones first. There is no `best` flag: order is priority.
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

## Capabilities

### New Capabilities
<!-- none -->

### Modified Capabilities
- `ipa-api`: response grouped by dialect, PoS hint and ordering, smia-side phrase
  assembly, unified notation, nst data completeness.

## Impact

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
