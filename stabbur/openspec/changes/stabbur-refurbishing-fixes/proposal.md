## Why

Three frictions the operator hit in daily authoring, from the `refurbishing-fixes`
batch (items 6, 7, 8). Each one has the same shape: the editor already knows
enough to do the right thing and makes the operator take a detour instead.

- The inflection gate asks smia once, with the note's text as it read when the
  gate opened. Fixing a typo in the text while the gate is open leaves the
  candidate list answering the old query, and `prefill()` refuses to re-enter
  with *"Continue first"*. The only way back is Continue, then the Word
  section's re-open button — two gestures and a throwaway agreement to undo a
  typo.
- Pulling from the Related-expressions drawer throws the meaning away. A pulled
  **example** carries the sentence alone; a pulled **sense line** flattens the
  expression's definitions into a parenthesised string,
  `samle seg (samles; møtes)`, which is a sense pretending to be an example.
  The senses model has had pills, languages and a complement since
  `stabbur-senses-model`; the drawer never started using them.
- A ready note cannot go back to draft (D176), for a good reason — it may
  already be a card on the phone. But the operator's actual need, reworking a
  ready note's content, is served today only by `Duplicate` → `Delete` →
  Replace picker: three steps, each of which can be left half-done.

## What Changes

**The gate re-asks on demand (item 6).**
- A re-run control in the inflection gate's footer, between `Edit` and the
  countdown/`Continue` cluster, re-asks `/inflections` — and every kind the
  operator put in Stage 1 — with the note's text **as it reads now**, without
  leaving the gate.
- The gate marks its own list as answering an older query when the note's text
  has moved on. It never re-asks by itself.
- Re-running stops a running automatic-continue countdown, exactly as `Use` and
  `Edit` already do.

**Expression pulls carry meaning (item 7).**
- A pull from the drawer carries the drawer sense's **definition pills,
  per language**, plus a complement — never a parenthesised string. The
  parenthesised form is removed, not kept as a fallback.
- The destination decides the shape: a **gap** builds a new sense from the
  drawer sense (pills, complement, and the pulled example inside it); an
  **existing sense** unions the pills into it and appends the example; the
  **Unsorted tray** stays example-only.
- The expression's leftover words against the note's headword
  (`samle seg` vs `å samle` → `seg`) become the new sense's complement, beating
  the drawer sense's own. A merge into an existing sense never carries a
  complement across.
- One drawer sense binds to at most one sense on the note: every later pull
  from it is routed into the sense it already made, including a drag aimed at a
  gap.

**Back to draft is a swap (item 8).**
- A new `Back to draft` action on a ready note opens the existing Replace
  picker. The picked same-type note's content is written into the ready note's
  id — which keeps its id, its slot and its `ready` status — and the ready
  note's former content leaves as a **brand-new draft** that opens for rework.
  The picked note's own row is consumed, as a replace does today.
- This is **not** an un-readying. D176 stands unamended: no path sets a ready
  note's `status` to `draft`, `PATCH` with `status: "draft"` still answers
  `409`, and the editor's Draft button stays disabled on a ready note.

## Capabilities

### New Capabilities

None. All three items extend behaviour that already has a spec.

### Modified Capabilities

- `note-editor`: the inflection gate gains a re-run; expression pulls produce
  sense data rather than flat examples; the note actions gain `Back to draft`.
- `note-triage`: the two-phase Prefill requirement gains the re-run, and the
  countdown's stop conditions gain it.
- `notes-authoring`: a new operation that moves a ready note's content into a
  fresh draft while replacing it — stated explicitly so it is not read as a
  contradiction of "a ready note never goes back to draft".
- `similar-notes`: the Replace picker is reachable from one more entry point
  and its explanatory copy must state both halves of the swap.

## Impact

- `ui/ui.js` — the gate (`openGate`, `gateHtml`, `prefill`'s refusal), the pull
  (`pullOneItem`, `placeExample`, `sPerform`, `destButtons`, `xSenseLineRows`),
  and the note-actions menu plus the replace sheet (`rpSheet`).
- `ui/ui.css` — the gate footer control, the drawer's binding mark, the swap
  confirmation's two halves.
- `routes/notes.py` — `POST /api/notes/merge` gains the ability to spill the
  survivor's pre-merge content into a new draft in the same transaction. No new
  endpoint, no schema change, no migration.
- No change to the device plane, to what Mjølnir pulls, or to the
  `draft`/`ready` domain. D176 and `notes-authoring`'s 409 rule are untouched.
