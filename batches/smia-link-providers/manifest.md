# smia-link-providers

Batch opened 2026-12-15 from the `smia /links providers (forvo, filmot)`
package in `BACKLOG.md`'s Triage & Planned Packages.

## Packages

### smia /links providers (forvo, filmot)
projects: smia

- forvo not includes "overraske" when searching for "å overraske" and vice verca, same goes with "en/ei", and it also sometimes provides examplse, where it has no pronounciation for "vilje", but there is one for "med vilje" (or similar) like there is no "hus", but it should try "et hus" etc. let's see the api in detail
- forvo add implement as seprate provider i got an api key its in smia/.env as "FORVO_TOKEN". Use existing libraries if existent. let's discuss what it returns what goes in which field and how are we defining the dialect (should be just like dict_cc probably where i can specify manually the dialect of the speaker) 
- filmot must include channels: https://filmot.com/search/%22straks%22/1?channelID=UCYM3pKj9tFQOXc2XcJmj8Vg%2CUCbrUYR892qBNQyY3DEqfTBg%2CUC-kvsbMKDTLfbdzmgGQ7rNQ%2CUCztnwIx2n5Emrz8czAE7IpQ%2CUCqXBQZy_jJ-o8-xTaYiB12g%2CUC581Mv3nv_E2bzHpKI-1Svw%2CUCYtPCrC03j9txRKY1Kw3EFw%2CUC9ji5i742uSV6hR4Cb7P5rQ%2CUCfkUVxHfwtQE4yN9nDsJhAQ%2CUCqWoJZtKdR5j5gC8xrQV1lQ&lang=no&hideDeleted=1&gridView=1&, let it be easily configurable in smia
- forvo as link stays and filmot and forvo links should ignore the en/et/ei and complements and everything, but also provide a way if there is a deviation, 

## Dependencies

Single package — nothing to order.

Context for the design session (not an item, not a constraint): the
"ignore the en/et/ei and complements" half of the last item already has an
archived spec — `smia/openspec/changes/archive/2026-12-15-query-forms-and-spellings`
(QF, batch `stabbur-ui-review`), requirement "Link providers receive the
bare form". That change is archived but **not yet operator-accepted**
(`batches/stabbur-ui-review/OPERATOR-CHECKLIST.md`). The "but also provide a
way if there is a deviation" half is new.

## Status

| package | status |
|---|---|
| smia /links providers (forvo, filmot) | pending |

## Dropped / deferred

*(none yet)*
