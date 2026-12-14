# Acceptance — editor-panel-nav

Observed in the running dev stack with claude-in-chrome. "Phone" means a
390 px wide viewport; "desktop" means ≥ 1200 px.

1. Phone, word note `å kaste`, Inflections sheet open: every paradigm label is fully inside the sheet; `perfektum partisipp flertall` ends in `…`, and hovering/long-pressing it shows the full label. `document.querySelector('.shb').scrollWidth <= clientWidth`.
2. Phone, triage, gate on: pressing Continue on the Word tab selects the Sound tab.
3. Same with Continue automatically set to 3 s: after the timer fires the Sound tab is selected.
4. Settings → Prefill shows "Next tab after Continue" for Triage and for Note editor, both on by default; with Triage's off, Continue leaves the Word tab selected.
5. Audio sheet for a word with Oslo and Elverum recordings: within the east group, all Oslo rows come before all Elverum rows (and Fredrikstad rows, if any, between them).
6. Audio Prefill on such a word (east first in the dialect order) attaches an Oslo recording, not Elverum.
7. Desktop triage: with the Senses sheet open, pressing Ready & next shows the next note with no sheet open; same with the Related drawer open; same with `R`.
8. Phone: open and close the Senses sheet, the Related drawer, the ⋯ menu, and a field with the keyboard up, in any order 3 times. Afterwards, for each bar button, `document.elementFromPoint` at its centre returns that button (or a child of it), and tapping Ready & next advances.
9. Desktop triage bar reads, left to right: Save & mark ready, Skip, Previous, ⋯, Prefill, Ready & next. There is no Delete button on the bar.
10. Opening ⋯ in triage shows Delete; choosing it shows the existing delete confirm. Pressing `D` on desktop opens the same confirm.
11. Pressing Save & mark ready on the bar saves the note as ready and keeps it on screen (queue position unchanged).
12. The note-detail bar is unchanged: Notes, Draft/Ready, Duplicate, ⋯, Prefill, Save.
