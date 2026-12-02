## Context

This is the stabbur half of smia's `smia-provider-unification`. smia's design (P1–P5) owns
the response shape. This file records only what stabbur does with it.

## Decisions

### S1 — stabbur takes `[0]` and never decides
For the transcription, stabbur:
- sends `{text, lang, provider, pos}`, where `pos` is the note's part of speech;
- uses smia's order as the priority;
- does no sorting, stripping, assembling or PoS parsing of IPA.

### S2 — Ordered dialect preference, dialect-major Prefill walk
The operator orders the six dialects in settings. The default is smia's fixed order:
standard, east, southwest, west, central, north.

Prefill walks **dialect-major**:

```
for dialect in preference:
  for provider in the provider order (strict, as today):
    take the first non-partial candidate of groups[dialect]
```

The strict provider-order rule of today's Prefill still applies inside each dialect.
A `partial: true` candidate is never auto-picked.

### S3 — Using a candidate replaces the field
Phrase assembly is smia's job, so the transcription field is always filled by
**replacing**. Removed:
- appending a single token's transcription;
- client-side assembly with the `…` gap;
- the `asm` row;
- the per-word token rows.

smia's read-only `tokens` breakdown may be shown under a phrase candidate. Its exact
layout is set by the pending mockup.

### S4 — Display
- The transcription is shown exactly as stored, without the added `/…/`.
- Each candidate's `pos` list and `place` are visible to the operator.
- The grouped layout is **pending its mockup**: which groups are open, and how
  near-identical groups are presented.

### S5 — Deliberate reversals (operator, 2026-12-02)
`stabbur/CLAUDE.md` records two rules this change reverses on purpose. Neither is a
bug fix.
- **"The suggest panel's Use on an IPA candidate APPENDS"** (`stabbur-triage-queues`
  D6). This goes because assembly moved to smia. Merge's "Take IPA" still REPLACES, so
  the two gestures are now consistent.
- **"No `pos` parameter is ever sent to smia. The ordering is stabbur's own"**
  (`stabbur-triage-queues` D5). This goes for IPA now. Translations and audio follow
  when those types are designed. *Never a filter* stays.

`stabbur/CLAUDE.md` is updated in the same build (task 1.7).

## Open Questions

- Whether existing stored transcriptions are migrated to the new notation, and if so
  how.
- The panel layout (mockup).
