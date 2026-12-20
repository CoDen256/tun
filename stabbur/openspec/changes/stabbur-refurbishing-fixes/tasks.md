## 1. Item 6 — the gate's re-run

- [ ] 1.1 Extract the gate's stage-1 lookup out of `openGate` into a function that takes the query, so it can run both on open and on demand; `openGate` keeps owning the gate's initial state (`E.gate`, `S.tab`, the countdown).
- [ ] 1.2 Add the re-run action: halt the countdown (`stopGate`, no restart), mark the gate loading, re-ask `/inflections` across the enabled providers and every Stage-1 kind with `E.f.text.trim()`, then redraw. The `note` box's stored row is rebuilt from the note, never from the answer.
- [ ] 1.3 Guard re-entrancy — a press while a re-ask is in flight does nothing — and keep `prefill()`'s `toast('Continue first')` refusal exactly as it is.
- [ ] 1.4 Render the control in `gateHtml`'s footer between the Edit link and the pause/Continue cluster, only in `mode === 'pick'`, with busy and suggested states (`mockups/gate-reload-and-draft.html`, section A).
- [ ] 1.5 Show the answered query in the smia box header and mark it stale when `E.f.text.trim() !== E.gate.query`; clear both marks once a re-ask answers.
- [ ] 1.6 Add the CSS for the control's three states, following the mockup's `.hold.rerun` rules and the `.prvh .q` stale treatment.

## 2. Item 7 — expression pulls carry meaning

- [ ] 2.1 Add a resolver that turns a drawer pull key into `{def, complement, example?}` — pills per language, the complement from the expression's leftover against the note's headword (leading `å` ignored) falling back to the drawer sense's own, and the example for a `rex` pull only.
- [ ] 2.2 Delete `pullOneItem`'s parenthesised branch and the whole flat-example path for `rl`/`rex`. Leave `sugex` (the Senses sheet's own examples) alone — it is a different source and is not in scope.
- [ ] 2.3 Rewrite the `rl`/`rex` branch of `sPerform`: gap → a new sense from the resolved pills + complement + example; existing sense → pill union per language (reusing `unionPills`) plus the example appended, leaving the target's complement untouched; tray → the example alone, and refuse a sense line.
- [ ] 2.4 Add the drawer-sense → sense binding in editor state (`E.sx`), set on the pull that creates a sense, and route every later pull from that drawer sense into it — including a drop aimed at a gap.
- [ ] 2.5 Teach `destButtons` the binding: name the bound sense as the first destination, disable "new sense" with the reason, and omit Unsorted for a sense line.
- [ ] 2.6 Draw the binding mark on the drawer's sense line and keep the existing `Used <n>` / tray marks working through `relUsedLbl`.
- [ ] 2.7 Make the drag path refuse a sense line over the tray, matching the menu.
- [ ] 2.8 Check `sSnap`/`toastUndo` still restore the whole gesture, binding marks included.

## 3. Item 8 — Back to draft

- [ ] 3.1 `routes/notes.py`: make `type` optional on `POST /api/notes/<id>/move` and accept a type equal to the note's own, dropping the `already a <type> note` rejection for that case only. Every other guard — live-and-ready, `_replacement_draft_error`, `_validate_form_values`, the `source_lang` check — stays.
- [ ] 3.2 Add the `Back to draft` item to the note's actions menu, on a stored `ready` note only, opening the Replace picker. The status control is not touched — Draft stays disabled with its D176 tooltip.
- [ ] 3.3 Reuse `rpSheet` for the picker: live same-type drafts, searchable, commit disabled until one is picked, the existing empty state with copy naming this action.
- [ ] 3.4 Add the confirmation step with the two halves stated separately plus the consumed-draft line, Back returning to the picker without committing (`mockups/gate-reload-and-draft.html`, section B).
- [ ] 3.5 Commit through `/move` with the note's own type and the open form's unsaved values, then open the returned new draft and surface the result line.

## 4. Tests

- [ ] 4.1 `tests/` — `/move` with the type omitted and with the note's own type: the new draft holds the pre-swap content, the ready note keeps id, type and `ready`, the picked draft is gone.
- [ ] 4.2 `tests/` — the rejections: a draft note, a tombstone, a wrong-type replacement, a mismatched `source_lang`; and that `PATCH {"status":"draft"}` still answers `409` afterwards.
- [ ] 4.3 `tests/` — a differing type still performs the NA6 type move, unchanged.
- [ ] 4.4 Walk `acceptance.md` end to end in the running UI and record what was observed per criterion.

## 5. Close

- [ ] 5.1 Update `stabbur/CLAUDE.md` where it describes the gate and the drawer pull, annotating the superseded claims in place rather than deleting them.
- [ ] 5.2 Add the ADR row for the `/move` generalisation to `docs/07-decisions.md`, noting that D176 is extended in reach, not amended.
