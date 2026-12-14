# Acceptance — note-list-filters

Observed in the running dev stack (claude-in-chrome; desktop ≥ 1200 px,
phone 390 px). The fixture needs at least 160 notes for the pager criteria,
created over several weeks. The tester seeds them through the API if the dev
DB has fewer, and includes notes `fyr`, `fyre`, `ta fyr`, and one note
whose first translation is ≥ 120 characters.

1. Desktop Notes: the table header reads Text, Type, Part of speech, Translation, Origin, Status, Audio, Created, Updated — no Complete column and no completeness bar anywhere on the page.
2. Clicking the Created header orders rows newest created first with ▼ on Created; clicking it again orders oldest first with ▲.
3. Each of the nine headers sorts the list by that column when clicked (the first two rows change accordingly, verified for Text, Origin and Updated at least).
4. The note with the ≥ 120-character translation shows its Translation cell ending in `…`; hovering shows the full text; `document.querySelector('.tbl').offsetWidth <= its container's clientWidth`.
5. Created picker: setting from = 30 days ago and to = 10 days ago lists only notes created in that window, and a chip reads `Created <d> – <d>`; ×-ing the chip restores the full list.
6. Created → "7 days" chip: lists only notes created in the last 7 days; chip reads `Created last 7 days`.
7. Has / missing: Audio = Missing and IPA = Has together list only notes with IPA and no audio; two chips appear.
8. Searching `fyr` (no column picked) lists `fyr` first, `fyre` second, `ta fyr` after them; the sort line/headers show Best match / no header marked.
9. With `fyr` searched, turning off the Text scope leaves only notes whose senses, examples or translations contain `fyr`; the last remaining scope chip cannot be turned off.
10. Searching `definition` lists no note whose senses merely have a `definition` key (seed one note with no such word in any value).
11. Pager with ≥ 160 matches at 50 per page: on page 1 « and ‹ are disabled and pages 1–4 are shown; clicking 4 shows pages 1–4… up to 7 that exist, with 4 marked; » goes to the last page and disables › and ».
12. Changing any filter while on page 3 returns to page 1.
13. Phone: Filters opens a sheet with sections Search, Status, Type, Part of speech, Origin, Source language, Has / missing, Created, Updated, Sort by; its button reads `Show N notes` and N changes as chips are toggled.
14. Triage → Edit queue shows the same sections in the same order plus Name at the top and Delete queue / Save queue at the bottom.
15. Saving a queue with Created = 7 days and sort Text ▲, then selecting it, shows a belt of notes created in the last 7 days in A–Z order.
16. A queue stored before the change with `updated_since: 7d` and sort `complete_asc` opens showing Updated = last 7 days and sort Updated ▼, without error.
17. "Triage these" from a filtered, header-sorted list opens the belt over the same notes in the same order.
18. The pager shows a Rows picker reading 50 by default; choosing 100 shows up to 100 rows and returns to page 1; reloading the page (or opening it in a second browser profile) still shows Rows 100.
