# Design — sense-synonym-lists

**SY1. Lists on the wire.** An item is `{definition: {nb?: [str], en?: [str],
de?: [str]}, complement?, labels?, examples?}`. Each list is non-empty and in
source order, with no duplicates by case-insensitive comparison. Examples are
unchanged (strings per language). D171's item shape is amended by D173.

**SY2. Merge unions.** `merge_items` keeps its merge rule (a shared value in
one language, same complement up to the object slot, transitive). The merged
value per language is the deduplicated union in first-appearance order, with
no joiner. The same applies to google's synonyms (today joined with ` / `).

**SY3. Per-provider split** (operator, 2026-12-14, accepted on the preview of
`rett`, `stille`, `fyr`, `falle`, `heim`, `motta`, `ro`, `ta`):

| provider | rule | live example |
|---|---|---|
| ordbokene (nb) | split on `,` and `;` outside `( )` / `[ ]` | `i samsvar med regler eller lover; riktig, korrekt; høvelig, passende` → 5 pills |
| lexin (nb) | same | `rank, rak; strak; motsatt av lut, bøyd` → `rank`·`rak`·`strak`·`motsatt av lut`·`bøyd` |
| kaikki (en) | same | `dish, course (part of a meal)` → `dish`·`course (part of a meal)`; `to fall, die` → `to fall`·`die` (no `to` carried, operator) |
| dict.cc api + static | never split; emit the list instead of `/`-joining | `Kerl/Typ/Bursche` → 3 pills; `to receive sb./sth.` stays 1 |
| google | never split; emit synonyms as a list | `hus / heimstad / bustad / hytte` → 4 pills |

The split applies to definition values only, never to examples, labels,
complements or `expression`. A part that is empty after trimming is dropped.
Known wrong split, accepted: ordbokene's `…; til forskjell fra vrang` becomes
its own pill.

**SY4. kaikki expressions filter.**
- A kaikki `/expressions` candidate SHALL contain the headword, or an
  inflected form of it, case-insensitively, as a word or inside a compound.
  Otherwise it is dropped.
- Text from ` = ` onward is removed (`falleferdig = tumbledown` →
  `falleferdig`).

On `falle` this removes `fall`, `fallen`, `ramshackle`, `noen`,
`be discontinued`, `break down`, `tumble down`, `fall down`,
`coincide with`, `settle down`, `cease to apply` and `turn out well`. It
keeps `forfalle`, `overfalle`, `falle bort` and the rest.

**Cache.** Cached `/definitions` and `/expressions` payloads hold strings.
How they are invalidated is the builder's call (tier 2), but it must be a
written deploy step in `OPERATOR-CHECKLIST.md`.
