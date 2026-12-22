# Design: ordbokene-sense-splitting

## Context

`walk()` in `adapters/ordbokene_definitions.py` serves both kinds. Its items go
through `senses.split_values` (`,` and `;`) and `senses.Groups`, whose
`candidates()` always calls `merge_items`. LEXIN and kaikki share
`split_values`, and every provider shares `Groups`.

The operator settled the rules on 2026-12-22. The expected values below and in
the specs come from running these rules against live ord.uib.no data.

## Goals / Non-Goals

**Goals:**
- One ordbokene sense is one item, worded as ordbokene words it.
- `/definitions` and `/expressions` follow the same rules.

**Non-Goals:**
- Any change to dict.cc, google, LEXIN or kaikki.
- Rewriting senses already stored in stabbur.
- Any change to the response shape or to candidate ordering.

## Decisions

### OS1: split on `;` only
ordbokene uses the comma inside one explanation. A separate `;`-only splitter
is used for ordbokene; `split_values` keeps its behaviour for LEXIN and
kaikki. Brackets still protect their content. Separate explanations of one node
remain separate list entries.

### OS2: no merging
`Groups` gets an opt-out that ordbokene uses on both kinds. Homograph articles
still share one `(entry, pos, gender)` candidate; only their items stay apart.
`Groups.add` still ignores an item identical in every field.

`;`-only splitting alone would separate all 9 affected words in the sample, but
two senses that are both just `urt` would still join, so the rule is explicit.

### OS3: dropped comparison parts
The check runs on each part after placeholders are resolved and the text is
split. A part is dropped whole when it starts with `jamfør` or `til forskjell
fra`, ignoring case. These point at other words and are not meanings: removing
only the word `jamfør` would leave `svak bøyning` as a meaning of `sterk`.
The words in the middle of a part are left alone (`kjørebane, til forskjell fra
fortau, …`). A node left with no text follows the existing rule: an item with
its examples only, or no item when it has none.

### OS4: prefixes stay in the text
`_split_label` is no longer applied, so `brukt spøkefullt: avkom, pode` and `i
norsk folkemusikk: måte å stemme en fele på` are kept whole. The prefix is not
repeated in `labels`.

### OS5: `brukt som` notes are text
This reverses `senses-and-expressions` SE7's re-homing and
`dictionary-adapter-fixes` DA2.1-DA2.2.

| source | before | after |
|---|---|---|
| `god`: `brukt som adverb: i høy grad` | `adverb`: `i høy grad` | `adjektiv`: `brukt som adverb: i høy grad` |
| `stille`: `brukt som adverb:` | `adverb`: the enclosing sense's text | `adjektiv`: `brukt som adverb` |

A bare note keeps its examples and does not repeat the enclosing sense. A colon
with nothing after it is removed. An `adverb` candidate therefore appears only
when ordbokene has an adverb article. `switch_pos` and `POS_SWITCH_RE` have no
other caller and are deleted.

### OS6: placeholders resolve by id, not by type
`_item_text` expands `entity` and `relation` only. Live data also uses
`grammar` (`adv`) and `domain` (`mat`), which resolve to an empty string. Any
item without `text` or `lemmas` but with an `id` now goes through
`expand_entity`. `el` keeps its `/` form.

### Cache purge
An Alembic migration after `b4e7d1a95c23` deletes `lookup_cache` rows for
provider `ordbokene` and kinds `definitions` and `expressions`. Other
providers' rows are kept.

## Risks / Trade-offs

- `riktig, korrekt` is one pill in stabbur, so its duplicate check no longer
  matches it against `riktig` from another provider. Accepted by the operator.
- A `pos` hint of `adverb` no longer brings forward the adverbial use of an
  adjective. Accepted: the item stays with its adjective.
- A bare `brukt som adverb` item says little without its examples, but it is
  what ordbokene prints.
