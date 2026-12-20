# Acceptance criteria — stabbur-refurbishing-fixes

The review contract for the build phase. Every criterion below is an observable
end state, to be confirmed by **looking at the running UI** in dev compose with
claude-in-chrome — never by reading code, and never by an agent that wrote the
code. A criterion passes only when the described state was actually seen.

Setup for all five items: `cd stabbur && docker compose up` (its
`compose.override.yaml` publishes the port), the editor open on a word note, a
desktop viewport. The gate's setting (Settings → Prefill → Inflection gate) is
on, which is the default.

Reference mockups: `mockups/gate-reload-and-draft.html` (items 6 and 8),
`mockups/expression-pull-into-senses.html` (item 7). Items 15 and 16 have no
mockup by design decision — 15 adds no UI beyond messages on paths that are
silent today, and 16's whole behaviour is the two cases in A16.1 and A16.2.

---

## Item 6 — re-run the inflection gate

**A6.1** On a word note with the gate open on its candidate list, a re-run
control is visible in the gate's footer, between `Edit` and the
`Continue` button. It is not present while the gate is in its Edit form.

**A6.2** With the gate open on text `samle`, editing the note's text field to
`samles` and pressing nothing leaves the candidate list unchanged, and the
smia box visibly states it is still answering for `samle`, marked as stale.
The re-run control is visibly marked as suggested. *(Both marks must be
visible without hovering.)*

**A6.3** Pressing the re-run in A6.2's state replaces the smia box's rows with
candidates for `samles`, the gate stays open, and the note's Word section
still has no agreed headword — Continue has not happened.

**A6.4** After A6.3, the `note` box still shows the note's stored headword
marked `Used`. A re-run never removes or re-marks it.

**A6.5** While a re-run is in flight the control shows as busy and a second
press starts no second request (confirmed in the network panel: exactly one
`/inflections` burst per press).

**A6.6** With the gate open and the text untouched, the re-run control is
enabled and pressing it re-sends the lookup and redraws the list.

**A6.7** With Settings → Prefill → "Continue automatically" set to 5 s in
Triage, and Prefill-on-open on for Triage: open a word note in triage, let the
ring appear, press the re-run. The ring disappears, stage 2 does not start,
and after 10 s the gate is still open.

**A6.8** With a kind moved to Stage 1 (Settings → Prefill → Stages), a re-run
after changing the text sends that kind's lookup again with the new text, and
sends no definitions / audio / expressions lookup. *(Confirm in the network
panel.)*

**A6.9** Pressing `Prefill` while the gate is open is still refused with the
existing message and sends no request.

**A6.10** Re-running on a text no provider answers shows the gate's empty
state naming the new query, with the gate still open.

---

## Item 7 — expression pulls carry meaning

Setup: word note `å samle`, with sense ① holding nb pills `innsamle` and
`sanke` and one example. The Related drawer open with `samle seg` listed,
carrying a sense nb `samles` · `møtes`, en `gather`, and two examples.

**A7.1** Using the drawer example `Vi samler oss i gangen.` with destination
**New sense** produces a new numbered sense on the note holding: `samles` and
`møtes` as **two separate pills** on its nb line, `gather` on an en line, the
complement token `seg`, and that one example inside it. No pill, example or
complement anywhere on the note contains a `(` from this pull.

**A7.2** After A7.1, that drawer example's control reads `Used` with the new
sense's number.

**A7.3** Using the **second** example of that same drawer sense afterwards
offers, as its first destination, appending to the sense made in A7.1, and
offers no new sense. Committing appends the example to that sense and the
note still has exactly three senses.

**A7.4** After A7.1, dragging that same drawer sense's second example onto a
**gap** lands it in the sense from A7.1 — not in a new one — and the number of
senses does not change.

**A7.5** From a reset state, using `Vi samler oss i gangen.` with destination
**sense ①** leaves ① holding four separate nb pills — `innsamle`, `sanke`,
`samles`, `møtes` — plus a new en line `gather`, with the example appended
after ①'s existing one. The arriving pills and example flash and the flash
fades.

**A7.6** After A7.5, sense ①'s complement is still empty. The `seg` from
`samle seg` was not carried onto it.

**A7.7** Repeating A7.5 a second time adds no duplicate pill — ① still holds
exactly four nb pills.

**A7.8** Using a drawer example with destination **Unsorted** puts exactly that
example in the tray, creates no sense and changes no existing sense.

**A7.9** Opening the destination menu for a drawer **sense line** offers no
Unsorted destination.

**A7.10** Using a Norwegian-only drawer sense line (one with no en or de
pills) with destination **New sense** produces a sense whose nb line holds that
definition **as a pill**, with the leftover as its complement and no example.
Searching the resulting note for a `(` finds none from this pull.

**A7.11** `Undo` on the toast after any of the above restores the note to the
state before that pull, including the drawer's `Used` marks.

---

## Item 8 — Back to draft

Setup: a stored `ready` word note `samle`, and at least one live word draft.

**A8.1** On the open ready note, a `Back to draft` action is present in the
note's actions menu. The status control still shows `Draft` **disabled** and
`Ready` selected.

**A8.2** On a stored `draft` note, the actions menu lists no `Back to draft`.

**A8.3** `Back to draft` opens the Replace picker listing only live **word**
drafts. Its commit is disabled until one is picked.

**A8.4** With no other word draft in the database, the picker shows its empty
state and the commit stays disabled; closing it leaves both the note's status
and content unchanged.

**A8.5** Picking a draft and continuing shows a confirmation step naming,
as three separate statements: what the ready note's id will hold afterwards
and that it keeps its place; that the ready note's current content leaves as a
new draft which will open; and that the picked draft's own row is deleted.

**A8.6** Returning from that step to the picker leaves both notes unchanged —
confirmed by reloading the notes list.

**A8.7** Committing with draft `å samle` picked results in: the editor open on
a **new draft** whose content is the old `samle` (text, headword, paradigm,
senses, audio all present and playable); the note at the original id reading
`å samle` with status **ready** and the same id and type; and draft `å samle`
gone from the notes list. *(Verify the id in the notes list or the URL, not
only on screen.)*

**A8.8** Unsaved edits in the open editor at the moment of committing are
present in the new draft.

**A8.9** After A8.7, `PATCH /api/notes/<original id>` with `{"status":"draft"}`
answers `409` and the note is still `ready`. *(The one API-level check in this
list; it is the D176 guard and must be proven still armed.)*

**A8.10** Committing with a replacement that is not a live same-type draft
(another type, a tombstone, or a ready note) is rejected and neither note
changes.

**A8.11** The ready note's type change (`notes-additional-features` NA6) still
works exactly as before: picking another type on a ready note opens the Move
sheet and commits to a new draft of the new type. *(Regression check — the same
route now serves both.)*

---

## Item 15 — takes apply what the gesture was started on, and never fail silently

The repro below is **deterministic** — it does not rely on catching a race.
Use a note with at least two definitions providers enabled, so one list can be
rebuilt while another gesture is open.

**A15.1 (the repro, menu)** Open the Senses sheet on a word note. Open a
suggestion's destination menu. Without closing it, trigger a candidate
refresh — press a provider's re-run in the sheet, or let the gate's Continue
start stage 2. Then pick sense ①. **① gains exactly the suggestion the menu
was opened on**, with its pills and examples intact.

**A15.2 (the repro, drag)** Same, but begin a drag from a suggestion row,
trigger the refresh mid-drag, and drop on sense ①. Same result.

**A15.3 (the repro, expressions)** Open the Related drawer, open a drawer
example's destination menu, trigger a refresh of the expressions candidates
(the drawer's shared-query re-run, or the gate's Continue), then pick a sense.
The example is added to that sense.

**A15.4 (the wrong-content case)** Construct a refresh that returns a
**different number** of candidates for the same provider — change that
provider's per-provider query in the sheet and re-run it. With a destination
menu already open on a candidate from the old list, commit. The content
applied is the one the menu was opened on, not whatever now sits at that
index. *(Check the pills, not just that something arrived.)*

**A15.5** Before this change, A15.1–A15.4 produce **no visible change at all**.
Confirm at least one of them reproduces that way on the pre-change build, so
the fix is known to address the reported defect rather than a guess.

**A15.6** Every remaining abandon path shows a message. Force one — commit a
take whose destination sense was deleted while the menu was open — and a
message names what was not applied. Nothing in the senses editor changes.

**A15.7** Grep the senses/drawer gesture code for `undo.pop()` and confirm
every surviving site is accompanied by a visible message. *(The one
code-reading check in this document; it exists because the defect class is
"produces nothing observable", which cannot be swept for by observation.)*

**A15.8** Normal takes are unaffected: taking a suggestion into a sense, into
a gap, and into Unsorted all still work with no refresh in play, and `Undo`
still restores each.

---

## Item 16 — empty senses are removed

**A16.1** With sense ② holding one nb pill and no examples: delete the pill,
then click into sense ①. ② is gone and the remaining senses are renumbered.

**A16.2 (the guard)** With sense ② holding the single pill `samles` and no
examples: delete the pill and, **without leaving the row**, type `samles seg`.
② still exists and holds `samles seg`. It did not vanish between the two
gestures.

**A16.3** Press `+ Add sense` and click elsewhere without typing. The new
sense is removed.

**A16.4** A sense holding no pills, no examples and the complement `seg` is
removed once focus leaves it.

**A16.5** A sense holding no pills and two examples is **kept**, with both
examples. *(The SM10 shape. This one must not be swept.)*

**A16.6** Drag the last pill out of a sense that has no examples into another
sense. The emptied sense is removed, and `Undo` restores both the sense and
the pill.

**A16.7** Save a note that had an empty sense removed. The **save toast is
unchanged** — no count, no mention of senses. *(Operator's explicit call.)*

**A16.8** `POST`/`PATCH` a note via the API with
`senses:[{definition:{}, examples:[]}, {definition:{nb:["samles"]}, examples:[]}]`.
The write succeeds and `GET` returns exactly one sense.

**A16.9** Same for `{definition:{nb:["  "]}, examples:[]}` (blank pill) and
`{definition:{}, complement:"seg", examples:[]}` — neither is stored.

**A16.10** A merge whose result would carry an empty sense stores none, and
the merge itself succeeds.

**A16.11** Open a stored note that already has an empty sense, from before this
change. It is not shown, and saving the note persists its removal.
