# Proposal

## Why

Two small stabbur annoyances (batch `shadow-smia-pronunciation`, package
**stabbur small fixes**, designed 2026-12-01 without a mockup at the
operator's request):

- Pygmalion returns several recordings per word, one per dialect, and smia
  already labels each with `voice` ("Oslo", "Bergen", …) — but stabbur's audio
  suggestion list drops it, so the candidates look identical.
- Taking text or inflections in a merge *replaces* the survivor's value, which
  loses spelling variants; the operator wants them kept side by side, joined
  with " / ".

## What Changes

- Audio suggestion candidates show the provider's `voice` label, when one is
  sent, as the candidate's grey context line — for every provider, not only
  Pygmalion.
- Merge's **text** take and **inflections** take become **joining** instead of
  replacive: `kept / taken`, with spaces around the slash; a value equal to
  the kept one (ignoring case and whitespace) is not added; an empty kept
  value simply takes the other's. Inflections join slot by slot. Taking
  inflections still takes the part of speech (replacive, unchanged).
- The merge sheet's explanatory text states which takes join, which replace,
  which add.

## Capabilities

### New Capabilities
_(none)_

### Modified Capabilities
- `similar-notes`: text and inflections takes join with " / " instead of replacing.
- `smia-enrichment`: audio candidates show their `voice` label.

## Impact

stabbur only: `ui/ui.js` (audio candidate rendering, merge-sheet wording),
`routes/notes.py` (merge take semantics for text and inflections), tests. No
schema change, no smia change (smia already returns `voice`). The IPA,
lemma, POS and audio takes are unchanged — the IPA replace/append asymmetry
in stabbur/CLAUDE.md stays as is.
