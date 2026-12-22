# Proposal: ordbokene-sense-splitting

## Why

ordbokene's senses reach the operator distorted. For `en plante`, two separate
senses come back as one item, because both contain `urt` once their text is
split on commas and `merge_items` joins items that share a value. The comma
split also cuts single explanations into fragments (`levende organisme med
rot` / `stengel eller stamme og blader`). Prefixes such as `brukt spøkefullt`
are moved to `labels`, which stabbur shows while picking but never stores, so
the note loses them.

In a 35-word sample, 9 words had senses wrongly joined, among them `rett`,
`ta`, `god`, `gå` and `se`.

## What Changes

For `provider=ordbokene` only, on `/definitions` and `/expressions`:

- **OS1** An explanation is split on top-level `;` only, never on `,`.
- **OS2** Items are never merged for sharing a value. One definition node is
  one item.
- **OS3** A part starting with `jamfør` or `til forskjell fra` is dropped
  whole.
- **OS4** A leading `… :` prefix stays in the definition text. ordbokene emits
  no `labels`.
- **OS5** `brukt som <pos>` notes are ordinary text. The item stays in its own
  article's part of speech, and nothing is re-homed or borrowed.
- **OS6** Every placeholder that names an entry in the concepts table is
  expanded, whatever its type. Today `dyr` returns a sense reading only
  `brukt som`, because its placeholder has the type `grammar`.

No other provider changes: dict.cc and google keep merging, and LEXIN and
kaikki keep both the comma split and the merge.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `definitions-api`: ordbokene's split rule, merge exemption, dropped
  comparison parts, inline prefixes, part-of-speech notes and placeholders.
- `expressions-api`: the same rules on ordbokene's sub-articles.

## Impact

- Code: `adapters/ordbokene_definitions.py`, `adapters/_ordbokene.py`, and an
  opt-out of merging in `senses.py` (`Groups`).
- Data: cached ordbokene `/definitions` and `/expressions` answers are stale
  and are purged by an Alembic migration.
- Consumers: the response shape is unchanged, so stabbur needs no change.
  Notes already saved in stabbur are not rewritten.
- Decisions: amends D173 (ordbokene's split rule and merge).
