# Tier-2 decisions — batch kvern

One line each (`docs/15-agentic-workflow.md`). Everything the design record
already settled is absent from this list by definition.

- [kvern] chose query parameters on `/` over path segments for page addresses — because every asset URL in the page stays relative, so it is identical at `/kvern/` and on the standalone port.
- [kvern] chose the PROGRAMME's language and translated flag over the show's rollup for the line filters — because a Nynorsk episode of a Bokmål show must be findable under "Nynorsk", which the rollup would hide.
- [kvern] chose a seeded permutation for Shuffle under 2000 hits and a key rotation above it — because on a handful of hits two seeds otherwise landed between the same two lines and Shuffle visibly did not shuffle.
- [kvern] chose to resolve `*part*` to its index terms once per request (cap 4096, logged) over re-running the regex — because the unanchored regex walked the whole term dictionary ~50 times: 1.22 s against 27 ms.
- [kvern] chose `requests` over `urllib` for the NRK client — because one `Session` is the simplest way to hold exactly one connection open, which K6 requires.
- [kvern] chose a health port (5060) for `kvern-crawler` over a heartbeat file — because then the container probe is `libs/pyservice/healthcheck.py`, the same predicate as every other service.
- [kvern] chose to add `fail` and `wait` to the episode-state list using the crawler legend's existing colours — because the mockup never had to draw either and no new colour enters the palette.
- [kvern] chose to count an expired programme as Subtitled when kvern holds its lines and No subtitles otherwise — because the approved legend has five colours and none of them is "expired".
- [kvern] chose to REGISTER the service worker, unlike ore, which ships one unregistered — because an unregistered worker does not make a page installable.
- [kvern] chose to run the browser checks in the Playwright container over the host's Chrome — because Playwright's bundled driver does not start on this host (NixOS, measured) and D152 leaves no CI to install one in.
- [kvern] chose to answer `/api/search` with rows and `/api/search/counts` with the numbers — because on 30 M lines the rows are 92 ms and the counts 1.5 s, and design.md's own risk note says results first.
- [kvern] chose to list at most 2000 shows in the show filter — because a query matching more is one nobody narrows by show, and the truncation is logged rather than silent.
- [kvern] chose "added strictly AFTER a saved search was last opened" for its "N new" — because `added` has one-second resolution and starring a search otherwise made it claim "14 new" at once.
- [kvern] chose portable column variants (`JSON`/`BigInteger` with a Postgres variant) in the models AND the migration — because the API and crawler tests then need no cluster; Postgres still gets `jsonb` and `bigserial`.
- [kvern] chose to send NRK's category NAME beside its id everywhere the page draws one — because NRK's ids are slugs (`drama`) and the approved screen says `Drama`.
- [kvern] chose `TZ=Europe/Oslo` (overridable) for both kvern services — because the nightly check is the stack's only wall-clock schedule and "03:00" has to mean 03:00 where the operator is; everything else stays UTC.
- [kvern] chose to tell "no subtitles" apart from "the subtitles moved" by looking for the word elsewhere in the answer — because an absent list is a real and common answer, and a moved one looked identical.
- [kvern] chose to keep the tester's criterion checks as `tests/browser/test_acceptance.py` rather than delete them as throwaways — because they are `acceptance.md` written as something that runs.
- [kvern] chose to re-read the saved searches before the star acts — because they are shared with the phone, and acting on a stale list meant deleting a row that was already gone.
- [kvern] chose to leave an ignored show's programmes out of the crawler's counts, time left and percentage — because the crawl will never fetch them, and counting them promised a finish that never came.
- [kvern] chose "Stop trial" over a pausable trial — because Pause belongs to the full crawl, and a new trial skips what the stopped one finished.
- [kvern] chose to stop the crawl when a title list is unreadable, and only skip the letter on a 4xx — because retrying asked NRK the same question every ten seconds with nothing on the page.
- [kvern] chose trimmed nrk-klient recordings as parser tests — because the stand-in shares kvern's guesses and could not show they were wrong.
- [kvern] chose to take a category only from a title's own page and to open every series before downloading — because NRK's category listings all return the whole catalogue, and the download order needs categories to act on.
- [kvern] chose to repair the mislabelled categories at boot rather than with a script — because the state is recognisable from the run row, and it then cannot be forgotten.
- [kvern] chose to stream the archives as one plain `.tar` with a known length — because they are already compressed, a temporary copy would need their size again on disk, and without a length a broken download looks finished.
