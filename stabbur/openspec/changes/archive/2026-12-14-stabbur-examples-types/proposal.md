> **SUPERSEDED (2026-12-10) by `stabbur-senses-model`** — written against the pre-afterfixes smia contract; do NOT build. Kept for its record; anything still valid is carried over explicitly in `stabbur-senses-model/design.md`.

# Proposal — stabbur-examples-types

> stabbur half of the *smia provider data, PoS ownership & responses* package
> (batch `shadow-smia-pronunciation`). Depends on smia's
> `smia-provider-unification` (`/examples` shape: `example`, `type`, `pos`,
> `translations {en, de}`, `sense`, `expression_examples`, `audio`; the `pos`
> hint; the `dictcc_api` examples provider). Build smia
> first, or both in one build.

## Why

smia's `/examples` now types every candidate (expression · example ·
quotation · sentence), carries part of speech, an English translation and a
sense, and gives expressions their own examples. stabbur's Examples sheet and
Prefill still treat every candidate as an anonymous sentence picked from the
first N providers. The operator wants to see what each candidate is at a
glance, turn any expression into its own note, and control Prefill as
"all expressions from chosen providers on top, then N other examples per
provider".

## What Changes

- **Examples sheet** (mockup `mockups/stabbur-examples-types.html`, to be
  implemented **1-1**): each row = a small type icon before the sentence, the
  abbreviated pos after it (highlighted when it matches the note), then the
  translation on line 2 (English then German, joined `/`) and the sense on
  line 3 — no labels, no source; a small speaker mark when a recording
  exists (v4). Type filter chips (All · Expressions · Examples · Quotations ·
  Sentences, with counts) at the top. Expression rows get a compact **+**
  button (New expression note); an expression's own examples are shown only
  in that popup.
- **New expression note** from any provider's expression: a dialog prefilled
  with text = the expression (lower-cased, final `.`/`!` dropped), type
  `expression`, translations en / de = the candidate's English / German, nb =
  its sense, examples = its `expression_examples`; when the candidate has a
  recording, an Audio section lists `/tts` recordings to play and pick (or
  No audio); all editable. Create makes a separate
  draft note; the current note is not changed; a toast offers Open; the row's
  + becomes ✓ (opens the new note).
- **Prefill for examples**: (1) **every** expression from the providers the
  operator switched on for expressions, in Examples provider order; then
  (2) the first N non-expression candidates of each provider, N set per
  provider (0 = none), in provider order; de-duplicated; appended as today.
- **Settings → Examples**: an Expressions on/off per provider (providers
  that can return expressions), a "Prefill takes N" stepper per provider, and
  the existing "Sentences in the suggestion sheet". **Removed**: "Providers
  to ask" and "Sentences per provider".
- **dict.cc** (`dictcc_api`, v4): a new examples provider of expressions
  only — its own sheet box after leipzig, an Expressions switch (default on)
  and no count.
- stabbur sends the note's part of speech as smia's `pos` hint on `/examples`
  and reads `example` (was `text`).

## Capabilities

### Modified Capabilities
- `note-editor`: example candidate display; how many candidates are requested
  and how Prefill picks them; new-expression-note action.
- `note-triage`: example prefill picks expressions first, then per-provider
  counts.
- `operator-settings`: the Examples section's controls; the per-provider
  count bounded by the sheet count.

## Impact

- `stabbur/ui/ui.js`, `ui.css`: sheet rows, filter chips, dialog, settings,
  prefill walk.
- `stabbur/db/models.py` + one alembic migration: drop `examples_count` and
  `examples_max_providers`, add the expression-provider set and the
  per-provider counts (data in the dropped columns is discarded — operator
  replaced those settings).
- `stabbur/settings_store.py`, settings API validation.
- `stabbur/CLAUDE.md` "Part of speech orders candidates" section: for
  `/examples` stabbur now sends `pos` to smia (smia orders).
