# Tasks

Browser checks run headless (Chromium), at 390 px and 1280 px.

## 1. Long definitions

- [ ] 1.1 Make definition pills and complements wrap (D8). Verify in a browser with a 100-character definition and a 60-character single word: the element at the centre of ⋯ is the ⋯ button, tapping it opens the menu, nothing passes the row's edge in read or edit state, and a one-line pill keeps its height.
- [ ] 1.2 Check the suggestion sheet and expressions popup, which share the style. Verify with before/after screenshots holding short and long pills.

## 2. Example order

- [ ] 2.1 Add Move up / Move down to the example menu, for senses and Unsorted. Verify A,B,C → A,C,B on C, Undo restores it, and the ends are disabled.
- [ ] 2.2 Add drag reordering within a list (D9). Verify A below C gives B,C,A with an insertion line; dropping in place adds no undo step; dragging onto another sense, including onto one of its examples, still appends there; suggestion and pill drags are unchanged.

## 3. Autosave

- [ ] 3.1 Build the per-note save chain and route the existing saves through it (D1). Verify with a delayed server that two quick edits arrive in order and the last one wins.
- [ ] 3.2 Add the background save with a moving baseline, no status and no blank text (D2, D3). Verify: caret and typed text survive a 2 s response; Ready selected plus an edit leaves the stored note a draft with the button on "Save"; clearing the text stores no empty text.
- [ ] 3.3 Arm on the first operator edit only (D5). Verify that opening a triage note with Prefill on open and automatic Continue, then pressing Back, sends no PATCH, and that one edit then saves everything.
- [ ] 3.4 Flush on every way out (D4). Verify a stored edit after: browser Back, opening another note, nav links, a half-typed definition, page hidden, and page closed. Verify that reopening at once shows the edit, and that note B never receives note A's data.
- [ ] 3.5 Settle the chain before delete, merge, replace, move and back-to-draft (D6). Verify with a delayed PATCH that no save lands after each operation.
- [ ] 3.6 Show "Saving…" / "Saved" and the failure message with Retry; limit the leave warning (D7). Verify offline in both editors, including Retry after leaving and Retry after a newer save.
- [ ] 3.7 Update the settings text (D10). Verify that Manual sends no automatic PATCH in either editor and that the old leave warning still appears.

## 4. Integration

- [ ] 4.1 Run stabbur's `pytest` suite and `bin/check-standards.sh`; all pass.
- [ ] 4.2 On the phone, with the installed app: edit a note and press Back; edit and open another note from an expression list; open the menu of a long sense; move an example up. Verify that every edit is there on return.
