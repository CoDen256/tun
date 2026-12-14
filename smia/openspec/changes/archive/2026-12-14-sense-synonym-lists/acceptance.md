# Acceptance — sense-synonym-lists

Observed against the running dev smia (`POST` with the internal token, cache
purged first). Each is an observable response, not a code reading.

1. `/definitions` `rett`, ordbokene: an adjective item's `definition.nb` is the array `["i samsvar med regler eller lover","riktig","korrekt","høvelig","passende"]`.
2. `/definitions` `rett`, lexin: an item's `definition.nb` is `["rank","rak","strak","motsatt av lut","bøyd"]`.
3. `/definitions` `rett`, kaikki: a noun item's `definition.en` is `["dish","course (part of a meal)"]`; `/definitions` `falle`, kaikki: an item's `definition.en` is `["to fall","die"]`.
4. `/definitions` `fyr`, dictcc_static and dictcc_api: an item's `definition.de` holds `Kerl`, `Typ`, `Bursche` as three entries; no entry contains `/` except within `jdn./etw.`-style terms, and `/definitions` `ta` dictcc_static has an entry exactly `to receive sb./sth.`.
5. `/definitions` `heim`, google: no `definition` value contains ` / `; an item's `nb` has ≥ 2 entries.
6. For every provider of `/definitions` and `/expressions` on `rett`, `fyr`, `falle`: every `definition[lang]` value is a non-empty JSON array of strings, with no two entries equal case-insensitively.
7. A second identical call (served from cache) returns byte-identical JSON to the first.
8. `/expressions` `falle`, kaikki: none of `fall`, `fallen`, `ramshackle`, `noen`, `be discontinued`, `break down`, `tumble down`, `fall down`, `coincide with`, `settle down`, `cease to apply`, `turn out well` is a candidate; `forfalle`, `overfalle`, `falle bort`, `falle sammen` are; `falleferdig` appears without ` = tumbledown`.
9. `/expressions` `fyr`, ordbokene: `i fyr og flamme` items carry `definition.nb` as arrays (`["i full fyr","overtent"]`).
