# Acceptance criteria: kvern

Observed in dev compose in a **headless browser** (1360 px, 720 px and 390 px wide, light and dark), plus shell and `psql`. The NRK stand-in serves the mockup's own shows and lines, so "as in the mockup" is checked side by side. A visible difference in layout, component, wording or behaviour is a failure unless `design.md` lists it under "Where the mockup stands in for something real".

## Stack

1. `docker compose up` at the root starts `kvern-backend` and `kvern-crawler` healthy, with no published port. `cd kvern && docker compose --env-file ../.env up` serves kvern on `127.0.0.1:5059`.
2. `/kvern/` is refused without the operator credential and opens with it. The status page and the zone switcher list kvern with the mill icon.
3. Database and role `kvern` exist, and the role cannot connect to `stabbur`.
4. With Postgres stopped, every page still loads and says in one line what is unavailable. After Postgres returns, search works without a reload.

## Search

5. `/kvern/` opens Saved and Recent with the box focused. Typing `gå på trynet` shows results while typing: 14 lines in 10 shows, in the mockup's order, "Da får jeg gå på trynet, da." first.
6. Exact matches are solid yellow as one piece; `gikk` in "Jeg gikk på trynet sist…" is underlined.
7. Dropping `gikk` removes the lines that contain only that form, and the count and the bars change with it.
8. `"gå på trynet"` leaves only exact lines. `*fisk*` finds words with "fisk" inside. `hund -naboen` shows no "naboen". `kanskje | sikkert` shows both.
9. Dragging over 2018–2023 adds that filter, and every result is from those years. Removing the filter restores all.
10. The numbers in the category, show and language lists equal the number of lines after choosing them.
11. "3 more" under Nattskiftet unfolds three lines in place, and "Show less" folds them.
12. Sort by Newest puts the newest line first regardless of category. "One line per show" off shows every line.
13. Ignoring Kveldsrunden from the third result removes it at once: 13 lines in 9 shows. Undo restores 14 in 10. After ignoring again and reloading, it is still gone, and it is listed in Settings and in the library under Ignored.
14. `sauene` within 2018–2023 shows "Nobody said that here." and offers "Search all years" with "1 line"; clicking it shows the line.
15. The star saves the search with its filters. A check that adds two matching lines makes it show "2 new" until it is opened.
16. Copying the address of a filtered search into a new window gives the same query, filters and sort.
17. The keys from the `?` list work, and typing `s` or `x` in the search box only types.

## Context and NRK

18. The arrow keys move the selection, and the picture, subtitle, "Open at" and transcript follow. Clicking a time in the transcript or a place on the strip moves the line.
19. Clicking a word in the transcript searches it with filters cleared.
20. "Open at 12:04" opens `https://tv.nrk.no/se?v=<id>&t=12m1s` in a new tab. With "On the line" chosen in Settings it ends in `t=12m4s`. For an expired programme it is disabled.
21. At 390 px, tapping a result opens the sheet with the same content and the menu.

## Library

22. Each state shows a count equal to the number of shows it lists. Norway only lists 3, with grey pictures.
23. Clicking a picture opens the show page, and the picture moves into place. Back returns to the same scroll position.
24. "Check again" on a Norway-only episode reads "Checking", then "Still Norway only". When the stand-in now offers subtitles, the row becomes subtitled and its lines are searchable.
25. Opening an episode shows its transcript; Esc closes it. "Search this show" searches only that show.

## Crawler

26. Before the first crawl the button reads "Start", and the stand-in has received no request. After Start, the number, the squares and the percentage in the navigation grow by themselves and the mill turns.
27. Killing the crawler container during a crawl and starting it again continues where it stopped. The stand-in's log shows no subtitle file fetched twice.
28. Pause stops all requests within one programme. Restarting only `kvern-backend` does not interrupt the crawl.
29. Doubling the speed halves the time left, and the stand-in's log confirms the new rate. It is never exceeded, also with "Check again" pressed during the crawl.
30. Moving a category to the top of "Order of download" makes it the next one fetched, and the order in results is unchanged. Switching a category off for download leaves its lines searchable.
31. When the stand-in answers 429, all requests stop for the stated time, the page says when it continues, and the history has "NRK asked to slow down".
32. A nightly check at a set time adds a new episode, marks one as expired, and leaves a history row with details. "Try failed again" clears two failures.
33. "Norway only" highlights its squares and fades the rest.

## Settings and backup

34. Dragging News to the top of "Order in results", with the mouse and with the arrow keys, puts the News line first among exact matches of `gå på trynet`. Switching Children off removes its line, and it is still being downloaded.
35. Every setting survives a reload and is the same in a second browser.
36. "Back up now" writes one file per year. A second press with nothing changed rewrites none.
37. Deleting the index and rebuilding it, and restoring an empty kvern from the archives, both give the same 14 lines for `gå på trynet`, with the stand-in switched off.
38. A backup run contains a dump of `kvern` with settings, saved searches and ignores, and without catalogue rows.

## The mockup

39. All 72 ported checks pass in all seven passes, with no script errors.
40. Each of the 26 screenshots in `mockups/screens/` matches the real UI on the same data, apart from the listed differences.

## Links

41. `/api/links?q=gå på trynet` with `INTERNAL_TOKEN` returns a total of 14, the search address, and 5 links from different shows, the first being the first search result. Without a credential it is refused. Lines of an ignored show are neither returned nor counted. With Postgres stopped it answers with an error within 1 second.
