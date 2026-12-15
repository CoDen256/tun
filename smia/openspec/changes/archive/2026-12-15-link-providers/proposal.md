## Why

Forvo and filmot have been `/links` providers only — a URL for a human to
open — on the standing belief that "forvo and filmot have no accessible API
and never will" (`registry.py`, D-T3). For filmot that is still true. **For
Forvo it is not**: the operator holds an API key (`FORVO_TOKEN` in
`smia/.env`), and it returns real recordings with named speakers and
downloadable audio.

That matters because Forvo's index is **literal**, which is the root of two
operator complaints. Measured against the live API on 2026-12-15:

| query | recordings |
|---|---|
| `overraske` | **0** |
| `å overraske` | 1 (alexanderen18) |
| `vilje` | **0** |
| `med vilje` | 1 (andrewh1112) |
| `hus` | 1 (Angelhead) |
| `et hus` | 1 (mabo3) — a *different* speaker |

A single query form is never enough. Today smia sends exactly one, so the
forvo link points at a page the operator can already see is empty. `/tts`'s
existing containment rule — *"offers every recording containing the query,
never a subset of it"* — is precisely the right semantics for this source,
and Forvo's `words-search` action answers it in one call.

Separately, filmot searches the whole of YouTube, where Norwegian learner
content is a rounding error. The operator keeps a list of ten channels worth
searching and has been pasting it into the URL by hand.

## What Changes

- **`forvo` becomes a `/tts` provider**, in addition to staying a `/links`
  provider. New adapter; discovery through `words-search`, recordings through
  `word-pronunciations`. It obeys the existing tts-api containment and
  superset-listing requirements with **no new vocabulary**.
- **A Forvo recording by a non-Norwegian contributor is never a candidate.**
  The API exposes `country` and nothing finer.
- **Forvo speakers get their dialect assigned by the operator**, reusing the
  existing `speaker_dialect` table and `/speakers` page unchanged. The API
  carries no city or region, so a dialect cannot be derived.
- **A second link provider, `filmot_channels`**, scoped to an
  operator-managed YouTube channel allowlist. The unfiltered `filmot`
  provider stays exactly as it is. With no channel enabled, `filmot_channels`
  is not offered at all.
- **`hideDeleted=1` is added to both filmot URLs.** This **reverses
  `dictcc-parsing-fixes` D4**, which recorded the parameter as incidental to
  an earlier pasted URL; the operator confirmed on 2026-12-15 that it is
  intentional. Recorded as an explicit correction, not a silent change.
- **The `/smia/` page gains a tab bar** — `Overview` (provider catalog,
  manual try-it, provider health) and `Settings` (filmot channels, speakers)
  — plus the channel editor itself.
- **No change to article/`å` stripping on `/links`.** Verified correct at
  HEAD across 15 cases; see "Already done" below.

Not breaking. `forvo` joining `/tts` adds a provider to a kind that already
requires the caller to name one; `filmot_channels` is an added entry in the
`/links` list, which stabbur already renders generically.

### Already done, deliberately not re-fixed

The backlog item *"filmot and forvo links should ignore the en/et/ei and
complements"* needs **no code**. It is `query-forms-and-spellings` QF1.5
(`bare_form`), archived 2026-12-15 and correct at HEAD across every case
tested. It looked broken only because the running container image predates
it. Its live acceptance belongs to `batches/stabbur-ui-review`'s checklist,
not to this change.

The paired ask — *"but also provide a way if there is a deviation"* — was
settled by the operator as **no change**: the forvo link stays a pure
function of `(query, lang)` with no network call. Accuracy lives on `/tts`,
where it now has real data behind it.

## Capabilities

### New Capabilities
- `filmot-channels`: the operator-managed YouTube channel allowlist — its
  storage, its editing endpoints, how a channel's name is resolved from a
  pasted URL, and how the enabled set becomes a `channelID=` parameter.

### Modified Capabilities
- `tts-api`: `forvo` joins the provider set; its candidate shape, its
  Norway-only contributor rule, and how its two-step lookup satisfies the
  existing containment and superset-listing requirements.
- `links-api`: `filmot_channels` is added as a link provider; `hideDeleted=1`
  is added to both filmot URLs (correcting D4); a link provider may be
  withheld when it has nothing to scope to.
- `smia-ui`: the page is split into `Overview` and `Settings` tabs, and
  `Settings` holds the new channel editor alongside the existing speakers
  table.

## Impact

- **New**: `smia/adapters/forvo.py`, a `filmot_channel` table + Alembic
  migration, channel CRUD endpoints in `app.py`, a channel editor and tab bar
  in `smia/ui/`.
- **Modified**: `smia/adapters/manual_link.py` (`filmot_channels`
  registration, `hideDeleted=1`), `smia/registry.py` commentary (its "forvo
  has no accessible API and never will" note is now wrong for `/tts`),
  `smia/ui/index.html`, `smia/ui/ui.css`, `smia/ui/ui.js`.
- **Config**: `FORVO_TOKEN` already exists in `smia/.env`; used by exactly one
  project, so it stays there (D151). `forvo` registers on `/tts` with an
  `available=` callable, so the provider is simply absent when the token is
  unset — no code change needed to turn it off.
- **Network**: one new outbound host (`apifree.forvo.com`) on the lookup path,
  and `www.youtube.com` on the add-a-channel path only — never on a lookup.
- **Unaffected**: stabbur (verified — it derives link providers from smia's
  catalogue and labels them by provider name), the device plane, every other
  kind.
