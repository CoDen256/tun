# ore-corpus Specification

## Purpose

How Øre turns the read-only CALST corpus that smia crawled into a catalogue of exercises, word pairs, contour patterns, intonation trials and playable takes, without copying, editing or re-downloading that corpus.

## Requirements

### Requirement: The corpus is read from smia's files, read-only, with no runtime dependency on smia

Øre SHALL read the CALST manifest, the intonation trials and the audio files from smia's committed `providers/` tree, mounted read-only. It SHALL NOT copy them into its own tree or database, SHALL NOT write to them, and SHALL NOT call `smia-backend` to serve exercises or audio.

#### Scenario: smia is stopped
- **WHEN** `smia-backend` is stopped and the operator opens `/ore/` and plays a drill
- **THEN** the home page, exercise pages and audio all work

#### Scenario: Standalone run
- **WHEN** `cd ore && docker compose up` is run on a fresh checkout
- **THEN** Øre serves the full catalogue with audio, without the root stack running

### Requirement: Scope is the sound exercises only

The catalogue SHALL contain every CALST exercise in the sections Sound contrasts, Sound clusters, Word accent, Stress and Intonation. It SHALL contain no Vocabulary exercise.

#### Scenario: Catalogue size
- **WHEN** the catalogue is loaded from the current manifest
- **THEN** it holds 299 distinct exercises: 255 sound contrasts (13 of them listed in two lessons), 29 cluster sets, 9 word-accent sets, 5 stress sets and 1 intonation set
- **AND** it holds no exercise titled "The alphabet", "Time 2" or any other Vocabulary title

### Requirement: Every exercise has a stable Øre id

Each exercise SHALL have an id that is unique in Øre and stable across restarts and re-imports of an unchanged manifest. CALST's `exercise_id` alone is not that id: all 29 cluster exercises have id 0, and some exercises are listed in two lessons. An exercise listed in two lessons SHALL appear once, under both lessons and sounds.

#### Scenario: Cluster exercises are distinct
- **WHEN** the operator opens "seil or speil" and then "dunst or dust"
- **THEN** the two pages show different word pools and their results are stored separately

#### Scenario: Results survive a restart
- **WHEN** the service restarts with the same manifest
- **THEN** every exercise keeps its id and its accuracy

### Requirement: Minimal pairs are reconstructed, and can be overridden by hand

For sound-contrast and cluster exercises, Øre SHALL pair the words of each pool into minimal pairs. Pairing uses the contrast's sounds and the spelling, with adjacent CALST word ids only as a tie-break, because adjacency alone produces wrong pairs. Words that cannot be paired SHALL be kept as unpaired members of the set, not discarded. A hand-maintained override file SHALL be able to fix or remove any pair, and it SHALL win over the heuristic.

For word-accent and stress exercises, a pair exists only where two words differ in pattern and form a minimal pair (Tonelag 1A–1C, Stress "Word pairs"). The other sets are pattern-classification sets with no pairs.

#### Scenario: Pair coverage
- **WHEN** the catalogue is built
- **THEN** at least 99% of sound-contrast words are in a pair, and `av`/`ap`, `vin`/`vinn`, `ski`/`sky` and `bindene`/`bindende` are pairs

#### Scenario: Override wins
- **WHEN** the override file un-pairs the heuristic's wrong pair `gi`/`hi` in "h - j initial" and pairs each word with another word from that pool
- **THEN** after restart that exercise page shows the overridden pairs, and `gi`/`hi` is no longer a pair

### Requirement: Contour patterns come from CALST's own tone and stress patterns

For every word with a `tonePattern` or `stressPattern`, Øre SHALL expose the pattern so the UI can draw its contour sketch. `L l r`, `L r` and `m L r` are tone 1; `Fh1 fh2 r` and `F r` are tone 2. Words in contrast and cluster exercises have no pattern, and no sketch is drawn for them.

#### Scenario: Tonelag pair
- **WHEN** the exercise page of Tonelag 1C is opened
- **THEN** `bindene` shows a tone-1 contour and `bindende` a tone-2 contour

#### Scenario: Contrast word
- **WHEN** the exercise page of "ɪ - i:" is opened
- **THEN** no contour sketch appears anywhere on it

### Requirement: Intonation trials come from CALST's own question → answer data

The intonation exercise SHALL be built from the LAC trials that smia's crawler stores. These are 30 trials of one question and three takes of an answer, exactly one take marked correct. Øre SHALL group trials that share the same three answer takes into groups (10 groups of 3). *(corrected during build, 2026-12-01: CALST serves 30 trials; 25, 26 and 27 share the "question" "Anne drar om et kvarter." with three different correct takes. The design probe keyed trials by question and saw 28; with the data kept as-is that group has 3 rows like the others, so there are 10 groups of 3.)* It SHALL keep CALST's data as it is, including:
- trials whose answer takes are different sentences;
- the trial whose "question" is a statement;
- the group whose correct takes do not form a diagonal.

Each answer take's stressed word SHALL be derived from the take's image name (e.g. `katt_hode` → katten, `12.00` → tolv), with a small hand-kept mapping for names that do not match a word.

#### Scenario: A group
- **WHEN** the intonation exercise page is opened
- **THEN** it shows a group with rows "Sitter hunden på trappa?", "Ligger katten på trappa?" and "Sitter katten på stolen?", and the correct takes stress katten, sitter and trappa respectively

#### Scenario: Data kept as CALST has it
- **WHEN** the intonation exercise page is opened
- **THEN** the trials with question "Anne drar om et kvarter." are present (three rows, each with a different correct take), with answers "Ivar så henne.", "Han så naboen." and "Han så henne på bussen." *(corrected during build: "the trial", singular)*

### Requirement: Takes are offered per dialect and voice

For every word, Øre SHALL know every local take by dialect and voice (sex). A take is played only if its file exists locally. A word with no take in the selected dialect SHALL fall back to an Oslo take, and the reveal after answering SHALL name the dialect and voice actually played. With "mixed speakers" on, takes SHALL be drawn from all dialects and both voices wherever they exist.

#### Scenario: Oslo-only material under another dialect
- **WHEN** the dialect is set to Bergen and an intonation or cluster drill is played
- **THEN** the audio plays (Oslo takes), and the reveal shows Oslo

#### Scenario: Mixed speakers
- **WHEN** mixed speakers is on and ten Identify items of "y - i:" are answered
- **THEN** the reveals show at least two different dialects or voices
