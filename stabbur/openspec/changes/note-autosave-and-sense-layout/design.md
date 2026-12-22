# Design

## Context

See `proposal.md` for motivation. Facts in `stabbur/ui/ui.js` that shape this:

- `router()` runs on `hashchange` and drops the editor state `E` without saving. Phone Back and opening another note both go through it.
- `rebase(note)` replaces the whole form with the server's answer. That is right after a Save press, and would destroy text typed during a background save.
- A pill's text reaches the form only on blur (`commitPed`). Other fields reach it on every input.
- `afterEdit()` runs after operator edits, but also after automatic ones: Continue on a countdown, and the empty-sense sweep.
- `payload(f, true)` includes status. Ready cannot be undone (D176).
- `.pi` and `.cpx` are `white-space:nowrap`. `.pi` is also positioned, so by CSS paint order its overflow covers `.snk` (⋯). This was read from the CSS, not reproduced in a browser.

## Goals / Non-Goals

**Goals:** no lost edit on any way out; no visible change beyond the Save button's text.

**Non-Goals:** autosaving new notes; merging edits made on two devices (last write wins, as today); renaming the stored setting.

## Decisions

### D1. One save chain per note
Edits schedule a save after about 1 s of quiet, and at least every 5 s during continuous typing. Saves of one note run one after another, and explicit Save, Skip, Send to back, Previous, Duplicate and Ready join the same chain. An older payload can therefore never land after a newer one.

### D2. A background save moves the baseline, not the form
Each save captures the note id and payload when it starts. On success it updates `E.stored`, the triage queue entry (found by id, not position) and the dirty baseline, which becomes the form **as sent**. It never calls `rebase()` or `render()`. Server normalisation shows the next time the note is opened.

### D3. Status stays out
Autosave sends `payload(f, false)`, and the new baseline keeps the stored status. A pressed but unsaved Ready leaves the button on "Save".

A blank note text is left out of an autosave, so clearing the field to retype it neither fails nor stores an empty note; the other fields still save.

### D4. Leaving flushes before `E` is dropped
At the top of `router()`, before page state changes: fold any open pill's text into the form without rendering (the storing part of `commitPed`, split out), then save if there is anything outstanding. `visibilitychange` to hidden and `pagehide` do the same with `keepalive`. If the body is over the browser's 64 KB `keepalive` limit, a normal request is sent.

The page being entered waits for that save before it fetches, for at most 3 s. Otherwise reopening the note could load the old version and later save it back.

*Alternative: block navigation until saved.* Rejected: Back cannot be blocked reliably, and it would feel stuck offline.

### D5. The first operator edit arms autosave
`E` starts unarmed. Operator input, gestures and an explicitly pressed Prefill arm it. Prefill on open, automatic Continue and the empty-sense sweep call `afterEdit` as automatic and do not. Once armed, everything in the form is saved, prefilled values included. Skip and Send to back keep saving as they do today.

### D6. Operations that change the note's identity settle the chain first
Delete, merge, replace, move and back-to-draft cancel the pending save and wait for a running one before sending their own request. After success, nothing older may be sent for that note. Merge and move already carry the form's current values; replace discards them by design.

### D7. Failures keep the payload
A failed save keeps its payload in memory and shows one message with Retry. In the open note, the next edit also retries. After leaving, the message names the note. Retry must not overwrite a newer save of that note. With autosave on, the browser's leave warning appears only for what autosave has not stored: a failed save or an unsaved Ready.

### D8. Wrapping is CSS only
`.pi` and `.cpx` get normal white space, `overflow-wrap:anywhere`, automatic height with the current 24 px as the minimum, and a maximum width of the row. A multi-line pill needs a smaller corner radius than 999px; one-line pills must look unchanged. The rule covers `.pi.ed`, the smaller sheet pills and the expressions popup, which share the class.

### D9. Example order: a drop position, not a new zone per gap
While an example is dragged, the rows of **its own** list accept it. The pointer in a row's upper or lower half decides before or after, shown as a line. The drop handler looks for the nearest *accepting* zone rather than the nearest zone, so dropping on another sense's example still falls through to that sense and appends. The phone menu gets Move up and Move down above "Move to", disabled at the ends, like the sense menu.

### D10. The settings text
The row "Leaving a note — Send to back, Skip, Previous" becomes untrue. Its small text changes to "Saves as you edit and when you leave". The control and its values stay.

## Risks / Trade-offs

- [Unfinished edits to Ready notes become readable by consumers] → Accepted and stated in the proposal; Manual turns it off.
- [A stale tab overwrites newer content] → Already possible with Save. Opening alone never writes, which limits it.
- [The OS kills the app before `pagehide`] → At most the last second or so of typing is lost.
- [Operator presses Ready, leaves without Save] → The note stays a draft, as today; the button keeps showing "Save".

## Migration Plan

UI files only. Deploy by rebuilding `stabbur-backend`; roll back with the previous image.
