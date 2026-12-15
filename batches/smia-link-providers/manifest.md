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

Scope confirmed during design: **smia only**. stabbur derives its link
provider list from smia's `/providers` catalogue, appends an unknown
provider enabled, and labels each button with the provider's own name
(`stabbur/ui/ui.js`, `settings_store.py` `resolve_kind_order`), so the new
`filmot_channels` link appears there with no stabbur edit. A stabbur change
turning out to be necessary is a tier-3 finding, not a fix.

## Status

| package | status |
|---|---|
| smia /links providers (forvo, filmot) | designed: `smia/openspec/changes/link-providers` (L1–L4, acceptance.md, mockups/) |

## Design record (2026-12-15)

Measured against the live Forvo API with the operator's `FORVO_TOKEN`:
`overraske` 0 / `å overraske` 1; `vilje` 0 / `med vilje` 1; `hus` 1 and
`et hus` 1 by *different* speakers; `pathmp3` downloads (200, `audio/mpeg`).
Those measurements are what the design rests on.

- **forvo becomes a `/tts` provider** as well as staying a `/links` one,
  under the **existing** containment and superset-listing rules — no new
  vocabulary. Discovery via `words-search`, recordings via
  `word-pronunciations`. Full superset contract, exact matches first
  (operator); `et hus` finds `hus` too, since both share the headword.
- **Non-Norwegian contributors are never candidates** (operator). The API
  carries `country` and nothing else.
- **Dialect stays operator-assigned**, reusing the existing
  `speaker_dialect` table and `/speakers` page. The operator asked whether
  Forvo's location could pick the dialect: **it cannot** — no city, no
  region, and no `user-info` action on this key tier. Only a scrape of
  forvo.com profile pages could, which was not taken up; if wanted later it
  comes back as its own backlog item.
- **`filmot_channels` is a second registered link provider**, not a second
  URL on `filmot` — which is what keeps the package smia-only and gives the
  link its own toggle in stabbur for free. Both links are offered (operator).
- **`hideDeleted=1` is added**, explicitly **reversing
  `dictcc-parsing-fixes` D4**, which had recorded it as incidental to an
  earlier paste. The operator confirmed on 2026-12-15 that it is intentional.
- **Channel names resolve from the channel page's `og:title`** on add only,
  best effort — verified working with no API key; all ten of the operator's
  channels resolved first try. A failed resolve never fails the add.
- **The `/smia/` page gains two tabs**, `Overview` and `Settings`, the latter
  holding Filmot channels and Speakers (operator). Mockup accepted and
  vendored into the change folder.
- **The forvo `/links` URL is unchanged** — a pure function of
  `(query, lang)`, no network call. Pointing it at whichever entry actually
  holds a recording was offered and **declined** by the operator.

## Dropped / deferred

- *"forvo as link stays and filmot and forvo links should ignore the en/et/ei
  and complements and everything"*: **closed as already fixed**, no code in
  this change. Verified correct at HEAD across 15 cases — it is
  `query-forms-and-spellings` QF1.5 (`bare_form`), archived 2026-12-15. It
  looked broken only because the running container image predates it (that
  image has no `bare_form` at all). Its live acceptance belongs to
  `batches/stabbur-ui-review`'s checklist. The paired *"provide a way if
  there is a deviation"* half was settled as **no change** (see the design
  record above).

## Left to the builder's judgment (tier 2)

- The request-budget strategy against Forvo's free tier (batching, back-off)
  if the daily limit is reached in practice.
- Whether the channel list's reorder control is drag or up/down buttons —
  the spec requires only that the order is stable and stored.
- How stale `/links` cache rows are invalidated on deploy (both filmot URLs
  change). The step must land in `OPERATOR-CHECKLIST.md`.
