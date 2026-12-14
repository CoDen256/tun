# Tasks — sense-synonym-lists

- [ ] 1.1 `merge_items` returns list values (union, no joiner) (SY2)
- [ ] 1.2 google definitions emit synonyms as a list (SY3)
- [ ] 1.3 ordbokene, lexin, kaikki split values on top-level `,` / `;` (SY3)
- [ ] 1.4 dict.cc (api + static) emit lists, never `/`-joined (SY3)
- [ ] 1.5 kaikki expressions: headword-containment filter, ` = ` tail removed (SY4)
- [ ] 1.6 Key order and "absent fields omitted" still hold on cold, cached and `GET /definitions/{id}` paths
- [ ] 1.7 Tests per provider on the live examples in design.md
- [ ] 1.8 Cache invalidation for `/definitions` and `/expressions` as a deploy step (tier 2 how)
- [ ] 1.9 `docs/06-smia.md` item shape updated; ADR D173
