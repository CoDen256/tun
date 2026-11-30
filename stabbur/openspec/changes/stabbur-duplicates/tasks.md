# Tasks

## 1. Identical signal (server)

- [x] 1.1 Implement the normalised key and the identical relation (design D1) for one note (by id, or by unsaved text/type/inflections) — verify with pytest cases for "et hus"/"hus", "å vaske"/"vaske seg", "hus"(inflections ∋ "huset")/"huset", and word vs expression "hus" (not identical)
- [x] 1.2 Expose the per-note identical set to the editor (with reason per match) — verify with an API test returning reason "same text" vs "form of"
- [x] 1.3 Expose all identical groups (connected components) with members, ordered ready-duplicate groups first — verify with an API test on a fixture holding one ready+ready group and one draft group

## 2. Ready refill merge (server)

- [x] 2.1 Extend the merge request with an optional refill draft per merged-away ready note; reject ready-away without refill, refill not draft, type mismatch — verify with pytest, asserting nothing changed on each rejection
- [x] 2.2 Apply takes from B's pre-refill values, refill B wholesale from C incl. provenance, keep B's id/seq/type/status, hard-delete C, bump both updated_at, in one transaction — verify with pytest including the captured-draft case (capture not unattached afterwards)

## 3. Editor banner (UI)

- [x] 3.1 Banner above the fields in triage, note detail and new note, texts only with "+N" — verify against mockups/stabbur-duplicates.html screens "Editor banner"
- [x] 3.2 Popover (desktop) / bottom sheet (phone) with per-note details, Open (new tab) and Merge… — verify by clicking through in dev compose

## 4. Duplicates page (UI)

- [x] 4.1 Nav entry "Duplicates" between Notes and Grammar; page with header counts, two sections, group cards, desktop table rows and phone compact rows, empty state — verify against the mockup
- [x] 4.2 Group Merge…: survivor pick, then the merge sheet per remaining member — verify a 3-note group merges down to one

## 5. Merge sheet step 3 (UI)

- [x] 5.1 Refill step when the merged-away note is ready: same-type picker with search and hidden-types hint, effects summary, disabled commit until picked, commit label, confirmation dialog, no-drafts empty state — verify against the mockup's merge screens
- [x] 5.2 Enable "This note into '<other>'" for a ready open note, routed into the refill step — verify in the note editor

## 6. Phone Grammar tab (UI)

- [x] 6.1 Grammar tab only for type=grammar or linked rule; "+ Link a rule" row at end of Meaning; Unlink on the Grammar tab — verify at phone width for the three mockup states

## 7. Acceptance

- [ ] 7.1 Every criterion in acceptance.md observed in dev compose with claude-in-chrome by a tester that did not write the code
