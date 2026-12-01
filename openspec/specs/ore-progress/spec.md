# ore-progress Specification

## Purpose

What Øre remembers: every answered item stored server-side in the `ore` database, and the views derived from that data (accuracy on the sound map, weak contrasts, confusion, history, per-type breakdown), shared between the operator's devices.

## Requirements

### Requirement: Every answer is stored server-side

Øre SHALL store every answered item in its own database. A stored answer records:
- the exercise;
- the mode;
- the item: target word, partner or question;
- what was played (word, dialect, voice);
- what was chosen or typed, or the self-grade;
- whether it was correct;
- the time.

Skipped items (audio failures) SHALL NOT be stored. Øre is single-user: no profiles and no login screen, since the gateway's operator credential is the only gate.

#### Scenario: Persists across devices
- **WHEN** a round is finished on desktop and `/ore/` is opened on the phone
- **THEN** the phone shows that round in History and the updated accuracy on the sound map

#### Scenario: Database outage
- **WHEN** the `ore` database is unavailable and the operator opens `/ore/`
- **THEN** the page and its drills still load and play, the service reports degraded rather than healthy, and the UI shows that results are not being saved (D157)

### Requirement: Accuracy is shown where the material is

Øre SHALL show each exercise's accuracy and trend on its page. Each sound on the home charts SHALL show the accuracy of the exercises it takes part in, and sounds with no answers SHALL be marked unpractised.

#### Scenario: A sound becomes practised
- **WHEN** a full Identify round of "y: - i:" is completed on a fresh database
- **THEN** on home, `yː` and `iː` no longer show the unpractised outline, and their ring reflects the round's score

### Requirement: The Progress page

The Progress page SHALL show:
- **By type:** accuracy and volume per exercise type (vowels, consonants, clusters, word accent, stress, intonation), plus a "Pronunciation" line built from the Record & compare self-grades (match / close / miss).
- **Weak contrasts:** pairs ranked by miss rate, each with its last ten results, what it is usually heard as, and a drill button. Filterable by vowels, consonants and prosody.
- **A confusion grid:** what was played against what was chosen.
- **History:** activity per day over 30 days, and rounds grouped by day.

The exact content and layout of each section are those of the mockup.

#### Scenario: A weak pair appears
- **WHEN** `ski` is answered as `sky` in four of five Identify items
- **THEN** `ski`/`sky` appears among the weak contrasts with "usually heard as sky", and its drill button starts a round on that pair

#### Scenario: Self-grades counted
- **WHEN** a Record & compare round is graded 6 match, 3 close and 1 miss
- **THEN** By type's Pronunciation line shows those counts

### Requirement: The `ore` database is part of the backup set

The `ore` database SHALL be dumped by the nightly backup like the other service databases, so results survive a lost host.

#### Scenario: Backup run
- **WHEN** a backup run completes
- **THEN** its log shows a dump line for `ore`, and the commit contains the `ore` dump
