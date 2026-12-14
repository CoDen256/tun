# Spec Delta

## MODIFIED Requirements

### Requirement: Prefill settings cover the gate, automatic continue and stages
Settings → Prefill SHALL offer:
- Prefill on open, separately for Triage and Note editor;
- an Inflection gate toggle (default on);
- Continue automatically, per context, Off or 1–30 seconds (default Off),
  always visible;
- Next tab after Continue, per context (Triage, Note editor), default on;
- a Stage 1 / Stage 2 choice for definitions, IPA, audio and expressions
  (default Stage 2), with inflections shown fixed at Stage 1.

#### Scenario: Defaults
- **WHEN** settings have never been saved
- **THEN** both Continue automatically controls read Off, both Next tab after Continue toggles read on, and every kind reads Stage 2
