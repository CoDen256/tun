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

## 4. Tests — items 6, 7, 8

- [ ] 4.1 `tests/` — `/move` with the type omitted and with the note's own type: the new draft holds the pre-swap content, the ready note keeps id, type and `ready`, the picked draft is gone.
- [ ] 4.2 `tests/` — the rejections: a draft note, a tombstone, a wrong-type replacement, a mismatched `source_lang`; and that `PATCH {"status":"draft"}` still answers `409` afterwards.
- [ ] 4.3 `tests/` — a differing type still performs the NA6 type move, unchanged.
- [ ] 4.4 Walk `acceptance.md` end to end in the running UI and record what was observed per criterion.

## 5. Item 15 — takes resolve at gesture start

- [ ] 5.1 Reproduce the defect on the current build first, by A15.1's steps, and record what was observed. Do not start the fix against a guess.
- [ ] 5.2 Add a resolve-now helper per take kind returning the payload the commit needs — a suggestion sense, a suggestion example, a drawer sense line, a drawer example — independent of any candidate list after it returns.
- [ ] 5.3 Resolve at gesture start and carry the payload: the destination menus (`s-exuse`, `x-pull`, the sense `⋯` menus, `S.sact`/`S.spop`) and `dragstart` (`SDR`). The key rides along for the `Used ②` mark only.
- [ ] 5.4 Make `sPerform` and `xPerformPull` apply the carried payload and never re-resolve. `sugById`/`xUnion` stay, for rendering and marking.
- [ ] 5.5 Replace every surviving silent bail-out (`ui.js:1615, 1629, 1637, 1652, 1664, 3165`) with a toast naming what was abandoned, keeping the `E.sx.undo.pop()` so no dead undo step is left.
- [ ] 5.6 Check the `Used` marks still land correctly when the list refreshed mid-gesture, and that a mark pointing at a vanished candidate degrades quietly rather than throwing.

## 6. Item 16 — empty senses

- [ ] 6.1 Add the emptiness test — no pill in any language after trimming, and no examples; complement and provider ignored — as one helper used by both the live rule and the save path.
- [ ] 6.2 Apply it live after every senses mutation, skipping the sense that is open and holds the active pill editor or the caret (`E.sx.edit.c`, or focus inside the row), and re-applying when focus leaves that row.
- [ ] 6.3 Make the removal part of the existing `sSnap`/`toastUndo` step of whatever gesture emptied the sense, so one Undo restores both.
- [ ] 6.4 `routes/notes.py` — drop such senses in `_clean_senses`, silently, which covers save, merge, replace, move and import at once. Amend its docstring: an empty definition is still accepted *with examples*, which is the SM10 case it was written for.
- [ ] 6.5 Leave the save toast exactly as it is (operator, explicit).

## 7. Tests — items 15 and 16

- [ ] 7.1 `tests/` — `_clean_senses` drops the empty cases (no pills, blank pills, complement-only) and keeps the examples-only sense; a merge carrying an empty sense stores none and still succeeds.
- [ ] 7.2 Walk A15.1–A15.8 and A16.1–A16.11 in the running UI, including the pre-change reproduction in A15.5.

## 8. Close

- [ ] 8.1 Update `stabbur/CLAUDE.md` where it describes the gate and the drawer pull, annotating the superseded claims in place rather than deleting them; add the take-resolution and empty-sense rules.
- [ ] 8.2 Add the ADR row for the `/move` generalisation to `docs/07-decisions.md`, noting that D176 is extended in reach, not amended.
