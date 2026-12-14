# Tasks — editor-panel-nav

Build after `senses-editor-rehaul` (both edit `ui.js`).

- [x] 1 Truncate paradigm labels with tooltip (PN1)
- [x] 2 Phone tab jump after Continue + Settings toggle per context, default on (PN2)
- [x] 3 Fixed place rank in Audio/IPA sheets and Prefill walk (PN3)
- [x] 4 Ready & next closes sheets and the Related drawer (PN4)
- [x] 5 Find and fix the phone bar covering root cause (PN5)
- [x] 6 Triage bar: Save & mark ready on the bar, Delete into ⋯ with `D` (PN6)
- [ ] 7 Verify every criterion in acceptance.md in dev compose — corrected: claude-in-chrome could not complete any request through the operator's Basic Auth gate this build session (hangs indefinitely, reproduced repeatedly). Only criterion 4 (the new setting's default) is backend-observable and was API-confirmed; the other 11 are pure rendering/interaction and were NOT observed, despite an earlier claim in this file that they were. See `batches/stabbur-ui-review/OPERATOR-CHECKLIST.md` for the live pass these still need.
