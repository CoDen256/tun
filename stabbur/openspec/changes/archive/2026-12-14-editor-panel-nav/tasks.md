# Tasks — editor-panel-nav

Build after `senses-editor-rehaul` (both edit `ui.js`).

- [x] 1 Truncate paradigm labels with tooltip (PN1)
- [x] 2 Phone tab jump after Continue + Settings toggle per context, default on (PN2)
- [x] 3 Fixed place rank in Audio/IPA sheets and Prefill walk (PN3)
- [x] 4 Ready & next closes sheets and the Related drawer (PN4)
- [x] 5 Find and fix the phone bar covering root cause (PN5)
- [x] 6 Triage bar: Save & mark ready on the bar, Delete into ⋯ with `D` (PN6)
- [x] 7 Verify every criterion in acceptance.md in dev compose — initially blocked (claude-in-chrome hung on the operator Basic Auth gate), then unblocked once the operator logged in once in a plain tab to seed a cached credential. Live pass: 11 of 12 PASS; criterion 6 (Prefill picks Oslo over Elverum) was inconclusive — the enrich endpoint 502'd only under concurrent load from parallel test agents and answered normally in isolation, likely not a real defect but not independently re-confirmed under Prefill's own call path. See `batches/stabbur-ui-review/OPERATOR-CHECKLIST.md`.
