# Acceptance criteria — calst-intonation-trials

Observed with the crawler's own cache and shell; network only for the one real run.

1. After `python -m scripts.crawl_calst` (full run), `providers/calst/calst_intonation.json` exists and has an entry for each of the 8 dialects.
2. Oslo has exactly 30 trials *(corrected during build, 2026-12-01: this read "28", the count when trials were keyed by question, which folded trials 26 and 27 into 25; the operator's "keep CALST's data as-is" keeps all 30)*; every trial has 4 `wordList` entries (1 with `stressPattern` "Questions", 3 "Answers"), and exactly one answer per trial has `soundPosition` "CAnswer".
3. The trial whose question is "Løper jenta i skogen?" has its `CAnswer` on the answer whose image is `/sfiles/pictures/gaa_stort.gif`; the trial "Sitter hunden på trappa?" has it on `katt_hode_stort.gif`.
4. The trials with question "Anne drar om et kvarter." are present, verbatim (no clean-up): trials 25, 26 and 27, each with a different `CAnswer` *(corrected during build: this said "the trial"; CALST serves three)*.
5. Non-Oslo dialects have 30 trials each *(was "28", corrected during build)* with empty `sounds`, and the run still exits 0.
6. The coverage report prints the LAC line(s) and "0 missing" LAC takes; every Oslo LAC take URL's file exists under `providers/pygmalion/audio/Oslo/`.
7. A second run with the cache intact makes no LAC network request (verify with the network blocked) and leaves `calst_intonation.json` byte-identical (`git diff` empty).
8. `calst_manifest.json` is byte-identical before and after the change's crawl run, apart from what a normal LAS re-run would change (expected: nothing).
9. Feeding the crawler a cached LAC response with the `IntonationExerciseData` line removed makes the run report a failure and exit non-zero.
