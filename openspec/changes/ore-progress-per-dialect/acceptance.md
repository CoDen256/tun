# Acceptance criteria — ore-progress-per-dialect

Observed in a browser against a running Øre (throwaway instance and database are fine), plus psql for stored state. Visual contract: `mockups/ore-progress-mockup.html` (Jump → "Progress (new)"). "As in the mockup" means compared side by side.

## Per-dialect cells
1. On a fresh database with Bergen selected, answer ski/sky correctly 3 times in Match. The ski/sky Match cell shows ✓ in Bergen. Switching to Oslo, the same cell shows empty.
2. A fourth Bergen Match answer that is wrong turns that cell back to a 0 of 3 streak.
3. With Match and Identify done and Write it not done for ski/sky in Oslo, the pair shows 67% in Oslo.
4. Record & compare answers on ski/sky (any grades) change no pair cell and no %.
5. In All dialects mode, answer a mixed round. Each answer's `played_dialect` in the answers table equals the dialect shown in the reveal, and only that dialect's cell for that pair and mode changed (check two neighbouring dialects stayed the same).

## Roll-ups and N/A
6. A cluster exercise (Oslo-only) shows N/A for the 7 other dialects in its strip and pair detail. Finishing it in Oslo shows 100% in All dialects.
7. A contrast pair recorded in only some dialects shows hatched N/A segments for the rest, and its All dialects % is the average over the recorded ones only (compute by hand from the pair detail matrix).
8. A vowel's home ring in Oslo equals the average of the Oslo % of every pair it occurs in, across all its exercises. Check it against the API's pair list for that sound.
9. Switching dialect in the top bar re-tints the home rings. Bergen and Oslo show different values after answers made only in Oslo.

## Switcher and order
10. The top-bar pill shows the dialect and its %. Its menu lists All dialects plus 8 dialects with %, and picking Bergen updates the pill and Settings, and makes the next drill play Bergen takes. Turning the Settings mixed switch on shows "All dialects" in the pill.
11. On a contrast exercise page, Match is listed before Identify in the mode cards, pair cells and pair detail, and key 1 starts Match.

## Clear / undo
12. Clear progress on ski/sky (⋯ → confirm) empties its cells and %. The answers row count in psql is unchanged. Undo in the toast restores the previous cells and %.
13. After a clear without undo, new answers build progress from zero, and History still lists the earlier rounds.
14. On phone width, a long-press on a pair row offers Clear progress.

## Mixed rounds
15. A mixed Match round on "y: - i:" with round length 10 on a fresh database has 30 items, covering all 10 pairs and at least 3 dialects, with a mixed badge showing the size.
16. After ski/sky Match is done in every dialect that has its recordings, a new mixed Match round on that exercise contains no ski/sky item.
17. The mixed round summary lists the pair × mode × dialect cells completed in that round and how many are left.

## Progress page
18. Progress → By dialect shows the dialect × type matrix with a total column and an All row, as in the mockup. Clicking a dialect switches to it. Finishing a pair in Stavanger raises only Stavanger's cell.
19. The roll-up card shows a chosen sound's %, its pairs ranked, and an open pair's modes × dialects matrix, as in the mockup.
20. The existing views (By type with Pronunciation, Weak contrasts, Confusions, History) are still present and unchanged.

## Visual
21. Every "Progress (new)" Jump entry has a real counterpart matching the mockup at desktop and phone width, light and dark, with no console errors.
