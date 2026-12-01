# Design

## Context

See proposal.md. smia's Pygmalion adapter already returns
`{sha256, source, voice, context?}` per recording (`voice` = dialect). The
merge endpoint applies takes server-side, per field, as additive or replacive
(`similar-notes` spec).

## Goals / Non-Goals

**Goals:** voice visible on audio candidates; text/inflection takes keep both
variants.

**Non-Goals:** no smia change; no change to lemma, POS, IPA, audio,
translations or examples takes; no change to how a note's *stored* audio is
displayed (only the suggestion list); no splitting/normalising of existing
"/"-joined values.

## Decisions

- **D1 — voice is the context line.** An audio candidate's secondary line is
  its `voice`; if a candidate also carries `context` (Pygmalion fuzzy match,
  dict.cc phrase), both show, joined with " · ". Any provider that sends
  `voice` gets it — no per-provider branching.
- **D2 — one join rule for text and each inflection slot.** `join(kept,
  taken)`: if `kept` is empty → `taken`; if `taken` is empty → `kept`; if
  either side already contains the other as one of its " / "- or
  "/"-separated parts (compared case- and whitespace-insensitively) → `kept`;
  otherwise `kept + " / " + taken`. Inflections apply it per slot key over the
  union of both notes' slot keys; the `article` slot follows the same rule.
- **D3 — POS still travels with inflections**, replacively, as today
  (operator chose this; the spec's "Taking part of speech alone" is unchanged).
- **D4 — the join is server-side**, in the same transaction as every other
  take, and applies identically in the similar sheet, the duplicate-banner
  merge sheet and the Duplicates group merge (one endpoint). The take row's
  preview shows the joined result, not just the source's value.

## Risks / Trade-offs

- [A survivor's text becomes "do / doen", which the identical-note key and
  similarity signals treat as one string] → accepted; the operator edits the
  text afterwards if wanted. No automatic normalisation.
