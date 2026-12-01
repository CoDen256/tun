# Spec Delta

## ADDED Requirements

### Requirement: The intonation exercise's trial structure is crawled
For every exercise whose data is intonation trials (exercise 948, "Intonation - Focus"), the crawler SHALL also request type `LAC` for every dialect, parse `Calst.IntonationExerciseData`, and sample until the set of trials (keyed by `trialNumber` — *corrected during build: this said "by question", which folded trials 26 and 27*) is saturated, using the same caching, retry and failure isolation as `LAS`. It SHALL write the trials, exactly as CALST returns them, to `providers/calst/calst_intonation.json`, per dialect with its status and sample count. An `LAC` response with HTTP 200 and no parseable trials SHALL be a failure.

#### Scenario: Oslo trials
- **WHEN** the crawl runs
- **THEN** `calst_intonation.json` holds 30 Oslo trials *(corrected during build: "28" counted trials keyed by question; trials 25–27 share one question with different CAnswers and are kept verbatim)*, each with one question and three answer entries, exactly one of them with `soundPosition` `CAnswer`
- **AND** the trial for "Løper jenta i skogen?" marks the answer take whose image is `gaa_stort.gif` as `CAnswer`

#### Scenario: Dialects without audio
- **WHEN** a non-Oslo dialect returns the trials with empty `sounds`
- **THEN** its trials are stored, its status is recorded, and the run does not fail

#### Scenario: Re-run from cache
- **WHEN** the crawl is run again with an intact cache
- **THEN** no LAC request reaches the network and `calst_intonation.json` is byte-identical

#### Scenario: Every take is local
- **WHEN** the crawl finishes
- **THEN** the coverage report states how many LAC take URLs have no local file under `providers/pygmalion/audio/` (expected 0), and any missing one is listed
