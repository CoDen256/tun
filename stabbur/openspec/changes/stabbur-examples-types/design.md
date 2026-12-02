# Design — stabbur-examples-types

## Context

See proposal.md. The visible design is fixed by
`mockups/stabbur-examples-types.html` (version 3, accepted by the operator
2026-12-02: "this has to be 1-1"). Its floating switcher and phone frame are
mockup chrome only. The smia contract it reads is
`smia/openspec/changes/smia-provider-unification` (E1–E4, K/O/L/T/Z).

## Decisions (operator, 2026-12-02)

- **S1 — Row layout (mockup is normative).** Line 1: type icon (expression =
  speech bubble, example = lines, quotation = book, sentence = cylinder;
  colour per type, tooltip = type name) + the sentence + abbreviated pos
  (`POSAB`: subst/adj/verb/adv/prep/konj; accent when equal to the note's
  pos, muted otherwise). Line 2: English translation. Line 3 (fainter):
  sense. No "en"/"sense" labels; `source` is never shown. Rows keep smia's
  order inside each provider box; boxes keep the Examples provider order.
- **S2 — Type filter chips** at the top of the sheet (All + the four types,
  each with its icon and count); a box with nothing of the chosen type says
  "No <type> from <provider>".
- **S3 — New expression note.** Compact + button on every `type:
  expression` row, any provider. Dialog fields, all editable: Text = the
  expression lower-cased with a final `.`/`!` removed; type `expression`;
  Translations: `en` = candidate `translation`, `nb` = candidate `sense`
  (each only when present); Examples = `expression_examples` (empty state
  "<provider> gave no examples for this expression"). Create → a new draft
  note (same origin rules as a manual new note), current note untouched,
  toast "Created expression note “…” · Open"; the row's + turns into ✓ which
  opens that note (for the life of the sheet). Cancel/Escape closes.
  `expression_examples` are never listed in the sheet itself.
- **S4 — Prefill for examples.** (1) For each provider in the Examples
  order whose Expressions switch is on: **all** its `expression`
  candidates; (2) then for each provider in order: its first N
  non-expression candidates, N = that provider's count. Rows the note already
  holds are skipped (existing `exKey` rule); new rows append after existing
  ones; Force prefill still replaces. A provider switched off in Provider
  order contributes nothing. Provenance per added line as today.
- **S5 — Settings → Examples.** Hint "Expressions — Prefill puts every
  expression from these providers on top", one row per provider able to
  return expressions (today ordbokene, lexin, tatoeba, leipzig — i.e. not
  kaikki) with a toggle; hint "Other examples — how many Prefill takes from
  each provider, below the expressions", one row per examples provider with
  a 0–10 stepper; "Sentences in the suggestion sheet" unchanged; an
  explanation line that restates the current settings (mockup wording).
  Defaults: expressions on for ordbokene, lexin, tatoeba, off for leipzig;
  counts ordbokene 2, kaikki 1, lexin 1, tatoeba 1, leipzig 0; a provider
  not yet known to the settings reads 0 and expressions off.
- **S6 — Per-provider count ≤ sheet count** (keeps today's M ≤ K rule): the
  stepper's + is disabled at the sheet count, with the reason; the API
  rejects a violating save.
- **S7 — Request.** Every examples lookup sends `{text, lang, limit: K,
  pos: <note pos, if canonical>}` and reads `example`. One answer still
  serves both Prefill and the sheet.
- **S8 — Expressions vs `limit`.** smia ranks expressions first, so a small
  `limit` could be filled by expressions alone and starve the per-provider
  "other examples" count. Resolved on the smia side (smia change, E5):
  `limit` bounds the **non-expression** candidates; expressions are returned
  in full, capped at 10. The sheet therefore shows all of a provider's
  expressions plus up to K others.

## Migration Plan

One alembic migration: drop `settings.examples_count` and
`settings.examples_max_providers`; add the expression-provider set and the
per-provider counts (shape: builder's judgment, e.g. JSONB, with DB-level
bounds 0–10 like today's CHECKs). Existing values are not converted — the
operator replaced those settings; the new ones start at S5's defaults.
Recorded in OPERATOR-CHECKLIST as a one-time migration.

## Risks / Trade-offs

- [Many expressions for common words fill the note] → accepted by the
  operator; per-provider expression switches limit it; a cap can be added
  later.
- [ordbokene's expressions carry no English] → the dialog shows only nb; the
  operator adds en by hand or via the translations sheet.
