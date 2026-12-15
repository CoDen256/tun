# Acceptance criteria

Verified in dev compose by an agent that did not write the code, observing
the running UI with claude-in-chrome. Each item names its design section.

## NA1: the date range can be typed into

1. Notes list → open the Created filter → click the `mm` segment of From →
   the popover is still open and the segment is focused (highlighted).
2. Type `12`, `01`, `2026` with the keyboard alone. The popover is still
   open, From reads 12/01/2026 (locale order), and the focus is still in
   From. The table now shows only notes created on or after 2026-12-01, and
   the Created chip label reads `from 1 Dec`.
3. Click the `dd` segment of To and type a full date. The same holds: the
   popover stays open and the list narrows to the range.
4. Pick a From date with the calendar icon. The popover stays open and the
   filter applies.
5. The same steps 1-2 in the triage queue editor's filter sheet (its
   Created or Updated range) keep the sheet open, with focus in the field,
   and the typed bound still shows after the date is complete.
6. Clicking outside the popover closes it, and the chosen range persists in
   the chip.

## NA2: one-time normalization of stored notes

Run in dev compose against a seed that holds the cases below (task 2.4).

7. Before: `GET /api/notes/<id>` for seeded note A shows a sense with
   `definition.de` `["Kerl {m}", "Typ {m}"]`, note B `["sich [Akk.] verabschieden"]`,
   note C `["Typ {m}", "Typ"]`, note D `transcription` `/ˈkɑːlv/`, note E
   `transcription` `[ˈʋâtnə̌]`.
8. `normalize-stored --dry-run` prints A, B, C, D, E with before → after
   lines and a total. Afterwards `GET` shows all five unchanged, with
   `updated_at` unchanged.
9. `normalize-stored --apply`: A's pills read `Kerl`, `Typ`. B reads
   `sich verabschieden`. C has one pill `Typ`. D reads `¹kɑːlv`. E reads
   `²ʋatnə`. Each `updated_at` has advanced. In the editor, A's Senses
   section shows the pills `Kerl` and `Typ` with no braces.
10. A note whose definition holds `etw. [auf +Akk.]` still holds that
    bracket after apply.
11. A second `--apply` reports 0 affected notes.
12. Seeded note F is a listening note (its type hides senses) whose stored
    sense holds `definition.de` `["Typ {m}"]`. After `--apply`, switching F's
    type to word in the editor shows the sense pill `Typ`. The hidden value
    was cleaned, not deleted.

## NA3: a saved transcription is normalized

13. In the editor, paste `/ˈkɑːlv/` into Transcription and Save. The field
    then shows `¹kɑːlv`, and a reload still shows `¹kɑːlv`.
14. With `smia-backend` stopped, paste `/ˈkɑːlv/` and Save. The save
    succeeds (no error state), and after a reload the field shows `/ˈkɑːlv/`.

## NA4: a superset recording resolves to its own speaker

15. Open (or create) a word note `gull` and open the Audio sheet. It lists
    two dict.cc superset rows reading `et gull`, with two different voices.
    Pressing ▶ on the first and then the second issues preview requests for
    two **different** sha256 values (network panel), and each row plays.
16. Use on the second row: after Save, `GET /api/notes/<id>` shows
    `audio_blob` equal to the sha played for the second row, not the first.
17. A pygmalion superset row resolves to the recording of its own dialect and
    place. Two rows of different places with the same transcript play
    different sha256 values. (The builder names the word, or states in
    `DECISIONS-MADE.md` that the dev corpus holds no such pair.)

## NA5: alternative spellings (D175)

Mockup: `mockups/spelling-variants.html`.

18. Open a word note `å lyve` (verb) after its prefill, or after opening the
    Senses sheet so ordbokene has answered. Under the Paradigm, the row
    `+ Alternative spelling` shows dashed chips `juge`, `ljuge`, `lyge`.
19. Tap `lyge`. An indented **Alternative spelling** block appears reading
    `å lyge`, with its paradigm filled `lyger` / `løy` / `har løyet`, and the
    chip `lyge` is gone from the row.
20. Save and reload. The block is still there. `GET /api/notes/<id>` returns
    `variants` `[{headword:"å lyge", inflections:{… presens:"lyger" …}}]`.
21. Hover the block and use **Make primary**. Headword reads `å lyge` with
    paradigm `lyger…`, and the block reads `å lyve` with `lyver…`. The
    transcription and audio fields are unchanged. Opening the IPA sheet
    queries smia with `lyge` (network panel).
22. × on the block removes it. Undo restores it.
23. On note `å vedlegge`, click `+ Alternative spelling`, type `å legge ved`,
    and use the block's ✨. The paradigm fills `legger ved` / `la ved` /
    `har lagt ved`.
24. Notes list: searching `lyge` lists the `å lyve` note, with `å lyge` shown
    muted beside its headword (when `å lyve` is primary again).
25. Create a draft word note `å lyge`. The editor's related notes list
    `å lyve` with the reason `spelling variant`, and no identical-note
    warning appears.
26. Change `å lyve`'s type to expression and save. The variant blocks
    disappear. Change it back to word and the block is there again.
27. At phone width (≈380 px) the add row with chips is visible without hover,
    and the block's Make primary and × are reachable by tap.

## NA6: a ready note is never deleted, only replaced (D176)

Mockup: `mockups/merge-any-and-type-move.html`.

28. Draft `å vaske` open: the Similar notes sheet ends with **Merge with…**.
    Clicking it opens a search, and typing `rengjør` lists `å rengjøre` (ready)
    even though it is not a related note. Picking it opens the merge sheet
    for the pair.
29. In that sheet, "This note into 'å rengjøre'" commits with no replace
    step: `å vaske` is deleted and `å rengjøre` holds the taken fields.
30. Two ready notes `hus` + `huset`: "Into this note" on `hus` shows the step
    **Replace 'huset'** with only word drafts, and the commit stays disabled
    until one (`å vaske`) is picked. After commit, `huset`'s id reads
    `å vaske`, is ready, and draft `å vaske` is gone. No UI text on these
    screens contains the word "refill".
31. Ready open note `huset` with draft partner: "This note into '<draft>'"
    shows the replace step for `huset`.
32. Two drafts: merging deletes the non-survivor with no replace step.
33. Ready word `å ta farvel` → type menu → expression opens **Move to
    expression**. Commit stays disabled until word draft `å skylle` is picked.
    After confirm, a **draft** expression `å ta farvel` holding the sense
    `sich verabschieden` with complement `(med noen/noe)` is open. The
    original id (open it from the notes list) reads `å skylle`, word, ready.
    Draft `å skylle` no longer exists.
34. Draft `å tørke`: picking expression in the type menu switches the type in
    place with no sheet.
35. Ready word `å ta farvel` → tray → Delete note opens **Replace**. After
    picking `å skylle` and confirming, the same id reads `å skylle`, still
    ready, and draft `å skylle` is gone. `GET /api/notes?since=<before>`
    lists that id with the new content.
36. With no word drafts at all, the Move and Replace sheets show the empty
    state and their commit stays disabled.
37. `curl -X DELETE /stabbur/api/notes/<ready id>` returns an error status,
    and the note is unchanged with no `deleted_at`. The same call on a draft
    still deletes it (204).
