# calst-intonation-trials

## Why

Øre (root change `ore-calst-clone`) drills CALST's intonation exercise. The manifest has its 44 sentences but not their structure: the crawler asks every exercise for type `LAS`, and for exercise 948 ("Intonation - Focus") that is a flat list of 31 questions and 13 answers with no link between them. The structure lives in CALST's `LAC` type (`Calst.IntonationExerciseData`): 28 trials, each one question with three takes of an answer, exactly one marked correct (`soundPosition: "CAnswer"`). Probed during design on 2026-11-30: the same 28 trials for all 8 dialects, audio only in Oslo, all 58 Oslo takes already downloaded.

Batch `shadow-smia-pronunciation`, package *CALST clone* (the data half of it).

## What Changes

- `scripts/crawl_calst.py` additionally requests type **LAC** for exercises whose `LAS` pool carries intonation data (948), in every dialect, sampled to saturation by trial (question wordID/text) the same way pools are. Responses are cached the same way.
- Writes **`providers/calst/calst_intonation.json`**: per dialect, the trial list exactly as CALST returns it (`wordList` = [question, answer×3], `trialNumber`, `focusWord`), plus status/samples. The main `calst_manifest.json` stays as it is.
- The coverage report gains the LAC line(s); an LAC 200 with no `IntonationExerciseData` is a failure.
- No audio download step: every LAC take URL is already in the LAS pool (verified). A take missing locally is reported, never silently ignored.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `calst-crawl`: the crawler also captures the intonation trial structure (type LAC) for the intonation exercise.

## Impact

`scripts/crawl_calst.py`, new committed `providers/calst/calst_intonation.json`. No API, DB or pygmalion-provider change. Consumed read-only by Øre. Device plane untouched.
