# Acceptance — senses-editor-rehaul

Each criterion is observed in the running dev stack (claude-in-chrome, desktop
width ≥ 1200 px and phone width 390 px where stated), never by reading code.
Fixture: a word note `fyr` (substantiv, en) with sense ① `en:[guy, bloke]`,
`nb:[mann]`, example `en hyggelig fyr`; sense ② `nb:[ild]`, `en:[fire]`,
example `har du fyr?`; Unsorted `fyren i peisen`. smia `sense-synonym-lists`
is deployed.

## Model and migration (SR1, SR2)
1. A note stored before the migration with `definition.en = "car / automobile"` and `definition.de = "jdn./etw. mitnehmen"` reads back from `GET /api/notes/<id>` after `alembic upgrade head` as `en: ["car","automobile"]`, `de: ["jdn./etw. mitnehmen"]`.
2. `GET /api/notes?status=ready` returns every `senses[].definition[lang]` as a JSON array; no value is a string.
3. A note whose stored definition is `"riktig, korrekt"` still has the single pill `riktig, korrekt` after the migration (only ` / ` is split).

## Editor pills (SR3) — desktop
4. Opening sense ① shows `guy` and `bloke` as two pills on the en line, and no `/` anywhere in the sense.
5. Clicking `bloke`, typing `chap` and pressing Enter leaves the pills `guy`, `chap`; after Save and reload they are still `guy`, `chap`.
6. Clicking `+` on ①'s en line, typing `lad,` and then `fellow` and Enter adds two pills `lad` and `fellow`.
7. Dragging pill `guy` onto ②'s en line leaves ① en `[bloke]` and ② en `[fire, guy]`.
8. Dragging pill `mann` into the gap below ② creates sense ③ with `nb:[mann]` only; ① no longer has an nb line.
9. Adding pill `A Guy` to ①'s en line when `guy` is there adds nothing (pill equality).

## Editor pills (SR3) — phone
10. At 390 px, nothing in the Senses field is draggable; tapping pill `ild` opens an action sheet with Edit, Move to ① …/New sense, and Delete.
11. Choosing Move to → New sense on `ild` creates a new last sense with `nb:[ild]`.

## Delete and undo (SR4)
12. Clicking × on example `en hyggelig fyr` removes it at once (no menu) and shows a toast reading `Deleted · Undo`; clicking Undo in the toast restores it in place.
13. After deleting the example, then deleting pill `bloke`, pressing ↶ twice restores both; pressing ↷ once removes the example again.
14. Ctrl+Z with focus outside a text field undoes the last senses edit.
15. At 390 px, tapping example `har du fyr?` offers Delete, and Delete removes it with the same toast.

## Senses sheet (SR5, SR7, SR11)
16. Pressing the Senses sparkle opens the sheet; ordbokene's `mann, kar` row shows pills `mann`, `kar` and, beneath them, the examples `en hyggelig fyr`, `en sleip fyr`, `hva slags fyr var det?` as text (not a count).
17. Dragging only `hva slags fyr var det?` onto ① adds that one example to ① and no pill; that example row then shows `Used ①` and its siblings do not.
18. Use → Merge into ① on ordbokene `mann, kar` (with ① nb `[mann]`) leaves ① nb exactly `[mann, kar]` and appends only examples not already on ①.
19. At 390 px, an example's Use offers ①, ② and Unsorted, and choosing Unsorted puts it in the tray.
20. The sheet header shows the shared query and ↻ in both Provider and PoS grouping; each provider box has ✎ query in Provider grouping only.
21. Setting ordbokene's ✎ query to `fyre` re-asks only ordbokene (its box changes, kaikki's does not); switching to PoS grouping keeps the `fyre` answer.

## Related drawer (SR6, SR9, SR10, SR11)
22. Opening Related on `fyr` shows `i fyr og flamme` with both sense lines (`i full fyr; overtent`, `sterkt oppglødd`) and each line's example beneath it.
23. Dragging the line `sterkt oppglødd` onto ① adds the example `i fyr og flamme (sterkt oppglødd)` to ①; the line shows `Used ①`.
24. Dragging just `bilen stod i fyr og flamme` into Unsorted adds exactly that sentence to the tray.
25. Pulling dict.cc `Har du fyr?` into ② adds an example whose nb is `Har du fyr?` with en `Have you got a light?` and de `Hast du ein Feuerzeug?` shown under it.
26. Pressing + on dict.cc `å ta fyr` opens the create popup with type `expression` selected.
27. On note `falle`, Expression grouping shows one row for `falle så lang man er` / `å falle så lang en er` / `falle så lang en er`, one for `falle i god jord` / `å (ikke) falle i god jord`, one for `å falle i smak (hos noen)` / `å falle i smak hos en` / `å falle i ens smak`, and one for `falle for` / `falle for noe`.
28. On note `falle`, Expression grouping lists `falle for` (merged), `falle for fristelsen` adjacent to each other, and `falle i fisk`, `falle i god jord`, `falle i gråt` consecutively.
29. The drawer header shows the shared query and ↻ in both groupings; in Provider grouping, setting dict.cc's ✎ query to `falle for` changes only dict.cc's box.
30. After pulling items, the note's saved JSON contains the pulled examples and nothing else from the drawer.

## Prefill (SR8)
31. On a word note `fyr` with one sense `nb:[mann]` and Definitions base provider ordbokene, Prefill leaves ① as `nb:[mann, kar]` and appends `ild`, `fyrrom`, `fyringsanlegg` (caps permitting).
32. Running Prefill again on the same note changes nothing.
