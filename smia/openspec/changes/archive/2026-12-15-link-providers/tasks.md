## 1. forvo as a /tts provider

- [x] 1.1 Add `smia/adapters/forvo.py`: a client for `apifree.forvo.com` reading `FORVO_TOKEN`, with the two actions `words-search` and `word-pronunciations` (D2).
- [x] 1.2 Discovery: one `words-search` call per `(query, lang)`; drop every entry whose `num_pronunciations` is 0; keep each surviving entry's own text as its `transcript`.
- [x] 1.3 Apply the EXISTING containment rule to the surviving entries — headword = query with leading `å` and leading `en`/`ei`/`et` removed, case-insensitive; exact matches downloaded, supersets listed, subsets never offered (D3). Reuse the shared helper rather than re-implementing the headword rule.
- [x] 1.4 Collect: for each entry that will be offered, call `word-pronunciations` for its full recording list, so a multi-recording entry contributes all of them.
- [x] 1.5 Drop every recording whose contributor `country` is not Norway, before any audio is fetched (D4).
- [x] 1.6 Build candidates: `voice` = `username`, `transcript` = the entry's text, `source: "human"`; download `pathmp3` for exact matches into the existing audio cache and carry `sha256`; supersets carry `audio: true` and no `sha256` and fetch nothing.
- [x] 1.7 Order candidates within the provider by rate, then positive votes, then hits, leaving the cross-provider ordering `/tts` already applies untouched.
- [x] 1.8 Register `forvo` for `tts` with an `available=` callable on `FORVO_TOKEN`, keeping its existing `links` registration intact.
- [x] 1.9 Correct the stale comment in `smia/registry.py` ("forvo and filmot have no accessible API and never will") in place — annotate it, do not delete the original claim.

## 2. Channel allowlist storage and endpoints

- [x] 2.1 Add a `filmot_channel` model: channel id (PK), name, enabled, position.
- [x] 2.2 Add the Alembic migration creating it. No data migration — the table starts empty and an empty list is a defined state.
- [x] 2.3 Add endpoints to read the list, add channels, edit a channel's name and enabled state, reorder, and remove.
- [x] 2.4 Implement paste parsing: bare `UC…` id, `youtube.com/channel/<id>`, `youtube.com/@<handle>`, and a filmot search URL whose `channelID` carries several ids. Add every id found, in order; never duplicate an existing one; reject input with no resolvable channel without creating a row.
- [x] 2.5 Implement best-effort name resolution from the channel page's `og:title`, on add only (D8). A failure leaves the name empty and MUST NOT fail the add. Never overwrite an operator-typed name, and never call out on a `/links` lookup.

## 3. filmot_channels link provider

- [x] 3.1 Register `filmot_channels` as a second `links` provider that builds the filmot URL with `&channelID=` holding the ENABLED ids joined by `%2C`, in stored order (D5).
- [x] 3.2 Add `hideDeleted=1` to BOTH filmot providers' URLs, with an in-place note recording that this corrects `dictcc-parsing-fixes` D4 and why (D7).
- [x] 3.3 Withhold `filmot_channels` from the `/links` answer entirely when no channel is enabled; never emit a null or placeholder URL (D6). `filmot` and `forvo` are always offered.
- [x] 3.4 Leave the `forvo` link adapter untouched: still a pure function of `(query, lang)` on the bare form, still no network call.

## 4. UI

- [x] 4.1 Add the tab bar to `smia/ui/` — `Overview` (provider catalog, manual try-it, provider health) and `Settings` (filmot channels, speakers), Overview selected on load. Use the `.tabs` + `button[aria-selected]` convention from `stabbur/ui/ui.css` and `ore/ui/app.css` in smia's palette; keyboard-navigable (D9).
- [x] 4.2 Move the existing Speakers section into the Settings tab unchanged.
- [x] 4.3 Build the channel editor per `mockups/smia-link-providers.html`: per row an enabled checkbox, an editable name, the id, and a remove control; an add field; a live "N of M channels searched" count.
- [x] 4.4 Show the URL `filmot_channels` currently produces alongside the unfiltered `filmot` URL; when no channel is enabled, say `filmot_channels` is not offered instead of showing a URL.
- [x] 4.5 Show the add flow's states: resolving, resolved name, and "name could not be read — the channel was added anyway".

## 5. Tests

- [x] 5.1 forvo adapter: the measured cases as fixtures — `overraske`/`å overraske`, `vilje`/`med vilje`, `hus`/`et hus` as two exact candidates by different speakers, `hygge`'s four recordings, zero-pronunciation entries dropped, and the non-Norwegian contributor excluded.
- [x] 5.2 forvo registration: absent from `/providers` and `400` on `/tts` when `FORVO_TOKEN` is unset; present when set; still listed under `links` either way.
- [x] 5.3 `/links`: both filmot URLs carry `hideDeleted=1`; `filmot_channels` carries the enabled ids in order; it is absent when none is enabled; `filmot` and `forvo` are always present; the forvo URL is unchanged for `å overraske`.
- [x] 5.4 Channel parsing: a ten-id filmot URL adds ten channels; a duplicate is refused; unusable input creates no row; a failed name resolution still adds the channel.
- [x] 5.5 Confirm no `/links` code path makes a network call.

## 6. Verification against acceptance.md

- [x] 6.1 Work through `acceptance.md` in dev compose, observing each criterion in the running UI with claude-in-chrome — never by reading code or trusting logs.
- [x] 6.2 Write the deploy steps into the batch's `OPERATOR-CHECKLIST.md`: stale `links` cache invalidation (both filmot URLs change), `FORVO_TOKEN` present in `smia/.env` on the host, seeding the ten channels by pasting the backlog URL, and confirming the `og:title` fetch works from the VPS.
