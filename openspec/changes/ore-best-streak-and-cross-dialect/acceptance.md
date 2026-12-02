# Acceptance criteria — ore-best-streak-and-cross-dialect

Observed in a browser against a running Øre (a throwaway database is fine), plus psql.

## Best streak
1. Bergen selected: answer ski/sky correctly 2 times in Match. The Match cell shows 2 of 3 and the pair shows 22% in Bergen (⅔ ÷ 3 modes).
2. Three wrong answers in a row afterwards: the cell still shows 2 of 3 and the % is unchanged.
3. Reach 3 of 3, then answer wrong: the cell still shows ✓.
4. Match 3/3, Identify 2/3, Write 0/3 in Oslo → the pair shows 56%.
5. Clear progress → 0%; Undo → 56%. The answers row count never changes.
6. A pair at 3/3 in all counted modes is 100% everywhere above it; one cell short anywhere makes its parents at most 99%.
7. Server % and UI % agree (compare the API response with the UI for a sound ring, an exercise and All dialects).

## Cross-dialect
8. A mixed Match round on a multi-dialect exercise contains trials whose reference words and target are from different dialects (check `played_dialect` vs `ref_dialect` in the answers table); not every trial is cross.
9. A cross trial answered correctly raises only the target dialect's cell; answered wrongly it changes nothing.
10. Identify, Write, Tone and intonation rounds are unchanged.

## Phone
11. Finish a 30-item mixed round at 390 px: no horizontal shift or scroll; the result line spans the card; numbers hide when too small.
12. A 10-item round on phone and any round on desktop still show the numbered boxes.
