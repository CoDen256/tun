# Proposal — editor-panel-nav

Batch `stabbur-ui-review`, package `stabbur senses & expressions editor
rehaul`, change 2 of 4 (operator split, 2026-12-14). It is stabbur only and
builds after `senses-editor-rehaul` (both edit `ui.js`).

## Why

Small frictions from the operator's live review: inflection labels overflow
the sheet, the phone stays on the Word tab after the gate, Elverum sorts
above Oslo, sheets stay open after Ready & next on PC, the phone bar
sometimes hides its buttons, and Delete sits where Save & mark ready belongs.

## What Changes

- **PN1** (item 14) Paradigm labels in inflection suggestion rows are cut
  with `…`, with the full text on hover.
- **PN2** (item 15) Phone: the gate's Continue moves to the Sound tab.
  Settings → Prefill gets "Next tab after Continue" per context, default on.
- **PN3** (item 16) Recording places sort biggest first, inside each dialect,
  in the sheet and in Prefill.
- **PN4** (item 17) Ready & next closes any open sheet or the Related drawer.
- **PN5** (item 18) The phone bar is never covered.
- **PN6** (item 19) Triage bar: Save & mark ready replaces Delete. Delete
  moves into ⋯ and keeps `D`.

## Capabilities

### Modified Capabilities
- `note-editor-surface`: the triage bar; truncated paradigm labels.
- `note-triage`: Ready & next closes panels; the phone tab jump.
- `operator-settings`: the Prefill settings gain the toggle.
- `smia-enrichment`: the place order.

## Impact

`stabbur/ui/ui.js`, `ui.css`, `settings_store.py` (one new key). No data
change.
