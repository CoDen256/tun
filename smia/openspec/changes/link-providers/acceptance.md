# acceptance — link-providers

The review contract for the build phase. Every criterion is a **UI- or
API-observable end state**, checked in dev compose against a running smia
(claude-in-chrome on `/smia/`, or `POST` to the endpoint and read the
response). A criterion passes only when the described state was **observed**
— never by reading code, and never by trusting a log line.

Cases below are the ones measured against the live Forvo API on 2026-12-15.
If Forvo's data has since changed, re-measure and say so; do not quietly
adjust the expectation.

## L1 — forvo answers /tts

- **L1.1** `GET /providers` lists `forvo` under BOTH `tts` and `links`, and
  lists `filmot` and `filmot_channels` under `links` only.
- **L1.2** `POST /tts {"query": "overraske", "lang": "nb", "provider": "forvo"}`
  returns a **non-empty** `candidates`, holding one whose `transcript` is
  `å overraske` and whose `voice` is `alexanderen18`. *(The bare form has 0
  recordings on Forvo; a single-form lookup returns nothing here, so an empty
  answer is the exact failure this item exists to kill.)*
- **L1.3** `POST /tts {"query": "å overraske", ...}` returns the **same**
  candidate as L1.2, with a `sha256`.
- **L1.4** `POST /tts {"query": "et hus", ...}` returns **two** candidates
  carrying `sha256` — `transcript: "hus"` (`voice: "Angelhead"`) and
  `transcript: "et hus"` (`voice: "mabo3"`) — and `POST /tts {"query": "hus"}`
  returns those same two.
- **L1.5** In the same `hus` answer, `et lite hus`, `okkupert hus`,
  `Kunsternes Hus` and `Representantenes hus` each appear with
  `audio: true` and **no** `sha256`.
- **L1.6** `små hus` (a Forvo entry with 0 pronunciations) appears in **no**
  `hus` answer.
- **L1.7** `POST /tts {"query": "vilje", ...}` returns a candidate with
  `transcript: "med vilje"`, `audio: true`, no `sha256`; and `vilje`,
  `en vilje` and `med vitende og vilje` appear in no answer.
- **L1.8** `POST /tts {"query": "med vilje", ...}` returns one candidate
  **with** `sha256`, and `GET /tts/{that sha256}` serves bytes with an
  audio content type and a non-zero length.
- **L1.9** `POST /tts {"query": "hygge", ...}` returns **three** candidates —
  `astarkvedja`, `LilBlossom78` and `Voitk` — and **not** `MartinSalthe`,
  whose Forvo country is Germany.
- **L1.10** Every forvo candidate carries `source: "human"` and a `voice`;
  none carries `source: "synthetic"` or a `gender` key.
- **L1.11** With `FORVO_TOKEN` removed from the environment and smia
  restarted, `GET /providers` does not list `forvo` under `tts`,
  `POST /tts` with `provider: "forvo"` answers `400`, and `forvo` is still
  listed under `links`.

## L2 — forvo speakers take a dialect

- **L2.1** After L1.9, `/smia/` → Settings → Speakers lists rows with
  provider `forvo` for `astarkvedja`, `LilBlossom78` and `Voitk`, each
  showing `— unassigned —`.
- **L2.2** `MartinSalthe` appears **nowhere** in that list. *(He was never a
  candidate, so he was never cached.)*
- **L2.3** Selecting `east` for `astarkvedja` shows `saved` beside the
  dropdown, and repeating the `hygge` lookup returns that candidate with
  `dialect: "east"` — with the other two still carrying no `dialect` key at
  all (not `null`, not a guess).
- **L2.4** Reloading `/smia/` shows `east` still selected for
  `astarkvedja`.

## L3 — filmot_channels

- **L3.1** `/smia/` opens on the **Overview** tab showing Provider catalog,
  Manual try-it and Provider health, with Speakers and Filmot channels
  **not visible**.
- **L3.2** Clicking **Settings** shows Filmot channels and Speakers, hides
  the Overview sections, and the Settings button carries
  `aria-selected="true"`.
- **L3.3** Pasting the backlog's filmot URL (the one with ten
  comma-separated ids) into the add field and submitting leaves the list
  holding **ten** channels, in the URL's order.
- **L3.4** After that add, the names read `TVNorge`,
  `Norsklærer Karense`, `Norwegian Teacher - Karin`, `Speak Norsk`, `Røst`,
  `Visit OSLO`, `Norsk med Aria`, `Ola Norwegian`,
  `Erlend - Way 2 Norway`, `uttale.no`. *(If the `og:title` fetch is blocked
  in the test environment, L3.5 is the criterion that must still hold — and
  say which one you observed.)*
- **L3.5** With the name lookup failing (block the host or use a dead id),
  the channel is **still added**, its name is empty and editable, and the
  page says the name could not be read.
- **L3.6** Typing a name, reloading the page, and seeing the typed name —
  not a re-resolved one.
- **L3.7** Adding an id already in the list leaves the count at ten and says
  it is already listed; submitting text with no id creates no row and names
  the accepted forms.
- **L3.8** `POST /links {"query": "straks", "lang": "nb"}` returns entries
  for `forvo`, `filmot` and `filmot_channels`; the `filmot_channels` URL
  carries `channelID=` with the ten ids joined by `%2C` in list order, and
  the `filmot` URL carries no `channelID`.
- **L3.9** **Both** filmot URLs in that answer contain `hideDeleted=1`.
- **L3.10** Unchecking one channel and re-calling `/links` omits that id
  from the `filmot_channels` URL, while the channel is still in the list
  with its name — and the page's count reads `9 of 10 channels searched`.
- **L3.11** Unchecking **all** channels: `/links` returns **no**
  `filmot_channels` entry at all (not a null URL, not an unfiltered one),
  still returns `filmot` and `forvo`, and the page says `filmot_channels` is
  not offered instead of showing a URL.
- **L3.12** Removing a channel drops it from the list entirely, whereas a
  disabled one is still present.
- **L3.13** In stabbur's audio sheet, with smia's catalogue refreshed, the
  links row shows three buttons — `forvo`, `filmot_channels`, `filmot` — and
  Settings → Audio → Links offers an independent toggle for
  `filmot_channels`. **No stabbur file is modified by this change**; if any
  stabbur edit turns out to be needed, that is a tier-3 finding, not a fix.
- **L3.14** Restarting smia leaves the ten channels, their names, their
  enabled states and their order intact.

## L4 — article stripping (regression only, no new behaviour)

This item needed no code. These exist so a regression is caught.

- **L4.1** `POST /links` with `å overraske`, `en/ei utfordring`,
  `et hus`, `å ta farvel (med noen/noe)` and `å være (til stede)` produces
  forvo URLs for `overraske`, `utfordring`, `hus`, `ta farvel` and `være`
  respectively.
- **L4.2** The lone queries `å` and `en` are passed through unchanged.
- **L4.3** The forvo URL for `å overraske` is
  `https://forvo.com/word/overraske/#no` — i.e. the link does **not** follow
  the recording, and no request reaches `apifree.forvo.com` while serving
  `/links`.

## Out of scope — do not accept against these

- Anything requiring the live VPS, real TLS, a real phone, or production
  data. Those belong in `batches/smia-link-providers/OPERATOR-CHECKLIST.md`.
- The pre-existing `/links` stripping fix's **live** acceptance, which
  belongs to `batches/stabbur-ui-review`.
