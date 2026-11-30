# Tasks — calst-intonation-trials

## 1. Crawler

- [ ] 1.1 Detect intonation exercises (948, or `IntonationExerciseData` presence) and request type `LAC` per dialect with sampling to saturation by question, using the existing cache/retry/failure machinery.
- [ ] 1.2 Parse `Calst.IntonationExerciseData`; a 200 without it is a failure.
- [ ] 1.3 Write `providers/calst/calst_intonation.json` (per dialect: trials verbatim, status, samples); partial runs must not overwrite it (same rule as the main manifest).
- [ ] 1.4 Coverage report: LAC lines, plus the count/list of LAC take URLs missing locally.

## 2. Data

- [ ] 2.1 Run the crawl (exit 0), commit `calst_intonation.json`.

## 3. Verification

- [ ] 3.1 Every criterion in `acceptance.md`; unit test on a cached LAC response fixture.
