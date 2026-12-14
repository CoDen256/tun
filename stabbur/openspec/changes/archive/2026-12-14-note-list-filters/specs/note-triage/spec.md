# Spec Delta

## ADDED Requirements

### Requirement: Queues use the notes list's filter model
A queue's filters and sort SHALL be exactly the notes list's: the same
sections, in the same order, in the same component, plus a Name. A stored
queue using `updated_since` SHALL read as the equivalent relative Updated
range, and one sorted by completeness SHALL read as Updated, newest first.

#### Scenario: Same sections
- **WHEN** the operator opens Edit queue and the phone Filters sheet in turn
- **THEN** both show Search, Status, Type, Part of speech, Origin, Source language, Has / missing, Created, Updated and Sort by, in that order

#### Scenario: A created-range queue
- **WHEN** a queue is saved with Created = 7 days and opened three days later
- **THEN** its belt holds the notes created in the seven days before that later day
