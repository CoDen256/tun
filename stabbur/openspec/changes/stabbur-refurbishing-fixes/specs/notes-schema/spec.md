## ADDED Requirements

### Requirement: A sense with no pills and no examples is not stored
The system SHALL drop, on every write path, any sense whose `definition` holds
no pill in any language — a blank or whitespace-only pill counting as none —
and whose `examples` is empty. A `complement` or a `provider` SHALL NOT keep
such a sense. Dropping SHALL be silent and SHALL NOT make the write fail.

A sense that has examples SHALL be kept whatever its `definition` holds,
including `{}` — that is the shape the senses migration produced for a note
that had examples but no translations ("Word and expression notes hold their
meaning as senses").

#### Scenario: An empty sense is dropped on save
- **WHEN** a note is saved with senses `[{definition:{}, examples:[]}, {definition:{nb:["samles"]}, examples:[]}]`
- **THEN** the save succeeds and reading the note returns exactly one sense, `{definition:{nb:["samles"]}, examples:[]}`

#### Scenario: Blank pills are not pills
- **WHEN** a note is saved with a sense `{definition:{nb:["  "], en:[""]}, examples:[]}`
- **THEN** that sense is not stored

#### Scenario: A complement does not keep a sense
- **WHEN** a note is saved with a sense `{definition:{}, complement:"seg", examples:[]}`
- **THEN** that sense is not stored

#### Scenario: Examples keep a sense
- **WHEN** a note is saved with a sense `{definition:{}, examples:[{nb:"Vi samler oss."}]}`
- **THEN** that sense is stored with its example and an empty definition

#### Scenario: Every write path
- **WHEN** a merge, a replace, a move or an import would store a sense with no pills and no examples
- **THEN** that sense is not stored, and the operation itself succeeds
