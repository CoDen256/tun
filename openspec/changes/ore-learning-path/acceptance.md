# Acceptance criteria — ore-learning-path

1. Oslo, fresh database: the Path tab shows 10 rows; the first rows are Match 1/3 of exercises of different types; no Identify/Write row precedes the Match 1/3 row of its own exercise.
2. The home banner shows exactly row 1 of the Path tab, in Oslo, Bergen and All dialects.
3. Finish the step in row 1 (every pair of that exercise to 1/3 in that mode). The tab now shows the previous rows 2–10 in the same order, plus one new row 10.
4. Run a lesson that does not reach the level: row 1 is unchanged and its `n / N pairs` count rose.
5. Start row 5 directly and finish it. Row 5 is gone; the others keep their relative order.
6. Do an unrelated exercise by hand (not in the list): the list changes only by the steps that exercise completed.
7. Switch Oslo → Bergen: the list contains only Bergen-recorded exercises, and Oslo progress does not remove Bergen steps.
8. All dialects: the list is its own line; a started step is a mixed round restricted to the lagging pair × dialect cells; the step is done only when all recorded dialects reach the level.
9. Reading down a fresh Oslo list, the Identify row of an exercise comes after at least 2 other exercises' rows following its Match row.
10. After an exercise is 3/3 in every counted mode, its Record & compare row appears (and not before).
11. Reload the page and switch dialect back and forth: the list is the same every time for the same progress.
12. Phone and desktop width, light and dark, no console errors.
