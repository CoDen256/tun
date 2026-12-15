# smia-enrichment

## Purpose

Defines how stabbur's note editor obtains provider-sourced suggestions
(IPA, translations, inflections, TTS) from smia: stabbur proxies every
lookup server-side, never exposes smia's credential or address to the
browser, passes failures through unchanged, and takes ownership of any
audio the operator chooses to use.

## Requirements

### Requirement: Enrichment lookups are proxied to smia, never called directly from the browser
The system SHALL provide stabbur backend endpoints that forward `ipa`,
`translations`, `inflections`, `tts`, and `examples` lookups to smia on the
operator's behalf, attaching smia's own auth token server-side, so the
browser never holds or sends a smia credential and smia's network address
is never exposed to the client.

The system SHALL proxy exactly those kinds for which a note has a
corresponding field. A kind with no note field SHALL NOT be exposed through
the generic proxy.

#### Scenario: Operator requests a suggestion
- **WHEN** the browser calls the stabbur enrichment endpoint for a given kind
  (e.g. `ipa`) with a provider and the kind's input fields
- **THEN** stabbur forwards the equivalent request to smia's `POST /<kind>`
  with its own service credential (`INTERNAL_TOKEN` since `unified-auth` 4.6;
  written as `SMIA_AUTH_TOKEN`, now a retired name), and returns smia's
  response body to the browser unchanged

#### Scenario: Operator requests example sentences
- **WHEN** the browser calls the stabbur enrichment endpoint for `examples`
  with a provider and the query text
- **THEN** stabbur forwards it to smia's `POST /examples` and returns the
  response body unchanged, exactly as for any other proxied kind

#### Scenario: Browser never sees smia's token or address
- **WHEN** inspecting any request the note editor makes while suggesting
- **THEN** every request target is a stabbur-origin path, authenticated with
  the operator's existing stabbur bearer token only

### Requirement: The provider catalog is reachable through stabbur
The system SHALL expose smia's provider catalog (which providers are
currently configured per kind) through a stabbur-side endpoint, so the UI can
render per-kind suggestion rows without talking to smia directly.

#### Scenario: Client loads the suggestion panel
- **WHEN** the note editor opens a suggestion panel for a kind
- **THEN** it calls stabbur's provider-catalog endpoint and renders one row
  per provider currently returned for that kind, including providers that are
  dynamically unavailable (shown as such, not omitted silently without reason)

### Requirement: A lookup failure is surfaced as-is, with no retry or fallback
The system SHALL pass through a provider's failure (no entry found, provider
error, or unavailable) to the client exactly as smia reported it, and the
proxy SHALL NOT automatically retry the same kind against a different
provider. A single lookup yields a single provider's answer, and that
answer — including its failure — reaches the operator as itself.

This prohibition applies to the proxy's handling of a lookup. It does NOT
prohibit the operator from consulting several providers in an order they
configured themselves, provided that:

- the sequence is initiated by an explicit operator action, not by the
  proxy reacting to a failure;
- each provider is consulted through an ordinary, individually
  pass-through lookup; and
- the provider whose answer was used is identified to the operator, so no
  value ever appears without the operator being able to see where it came
  from.

The distinction is between the proxy silently substituting one provider's
answer for another's, which remains forbidden, and the operator running
down their own list with every step visible, which is permitted.

#### Scenario: Provider has no entry for the requested input
- **WHEN** smia responds that the named provider found nothing for the given
  input (e.g. an inflected surface form with no lexicon entry)
- **THEN** stabbur's proxy returns that failure to the client unchanged, and
  does not call any other provider in response

#### Scenario: Unknown provider or kind requested
- **WHEN** the client names a provider not currently configured for the kind,
  or a kind stabbur does not proxy
- **THEN** stabbur responds with an error listing the currently available
  providers for that kind, mirroring smia's own unknown-provider /
  provider-required error shape

#### Scenario: An operator-configured order is walked
- **WHEN** the operator triggers an action that consults their configured
  providers for a kind in order until one answers
- **THEN** each provider is consulted by its own ordinary lookup, each
  response is passed through unchanged, and the provider that supplied the
  value used is identified

#### Scenario: The proxy still does not substitute on its own
- **WHEN** a single lookup for one named provider fails
- **THEN** stabbur returns that failure and does not consult the next
  provider in the operator's order on its own initiative

### Requirement: Using a TTS candidate stores real stabbur-owned audio
Using an audio candidate SHALL store the bytes as a stabbur-owned blob and
reference it by content hash. Audio reached through the notes search above
is already stored and SHALL be referenced directly, without re-storing it.

#### Scenario: A provider candidate is stored
- **WHEN** a provider's audio candidate is used
- **THEN** the bytes are stored by stabbur and the note references their hash

### Requirement: An audio transcription can be proxied to smia's speech-to-text
The system SHALL provide a stabbur backend endpoint that, given a provider
and a reference to audio already stored in stabbur's own blob storage,
forwards that audio to smia's `POST /stt` as multipart with the operator's
requested provider, and returns the transcription unchanged. Unlike the
JSON-body kinds, this endpoint reads its input from stabbur's own storage
rather than from operator-typed fields, and SHALL require an explicit
`provider` on every request (no single-provider default), matching smia's
own `stt-api` contract.

#### Scenario: Transcribing a note's stored audio
- **WHEN** the browser calls the stabbur stt-enrichment endpoint with a
  provider and the sha256 of audio already in stabbur's blob storage
- **THEN** stabbur reads those bytes locally, forwards them to smia's
  `POST /stt` with the requested provider, and returns `{provider, text}`
  to the browser unchanged

#### Scenario: Provider omitted
- **WHEN** the stt-enrichment endpoint is called without a `provider`
- **THEN** the request is rejected, with no provider silently defaulted

#### Scenario: Referenced audio does not exist in stabbur's blob storage
- **WHEN** the stt-enrichment endpoint is called with a sha256 that has no
  corresponding stored blob
- **THEN** the request fails with a client error, and no call is made to smia

### Requirement: An operator-initiated cache bypass is forwarded to the enrichment service
The system SHALL forward a cache-bypass flag to the enrichment service when,
and only when, the client supplies one on an enrichment request, so that a
lookup the operator explicitly asked to re-run consults the provider again
rather than returning the service's cached answer.

The system SHALL NOT originate this flag on its own. Deciding to bypass a
cache is the operator's action, relayed by the proxy; the proxy remains a
pass-through and does not acquire a caching policy of its own.

#### Scenario: Client requests a forced re-run
- **WHEN** the browser sends an enrichment request carrying the cache-bypass
  flag
- **THEN** stabbur forwards it to the enrichment service alongside the
  request's other fields, and returns the resulting response unchanged

#### Scenario: Ordinary lookup is unaffected
- **WHEN** the browser sends an enrichment request without the flag
- **THEN** stabbur forwards the request without it, and a cached answer is
  returned as normal

#### Scenario: The proxy never forces on its own
- **WHEN** stabbur proxies any enrichment request the client did not mark
  for re-run
- **THEN** no cache-bypass flag is added by stabbur

### Requirement: Audio candidates show the speaker's voice
When an audio candidate from any provider carries a `voice` label, the
suggestion sheet SHALL show it as the candidate's secondary context line. A
candidate carrying both a context and a voice SHALL show both, context first,
joined with " · ". A candidate without a voice SHALL render as before.

#### Scenario: Several dialect recordings of one word
- **WHEN** the Pygmalion provider returns recordings of the same word from Oslo and Bergen
- **THEN** each candidate shows its dialect, so they can be told apart

#### Scenario: Context and voice together
- **WHEN** a candidate has context "ei avis" and voice "Oslo"
- **THEN** its secondary line reads "ei avis · Oslo"

#### Scenario: No voice
- **WHEN** a provider's audio candidate carries no voice
- **THEN** it is shown exactly as before

### Requirement: Transcription candidates are grouped by dialect and Use replaces
The IPA suggestion sheet SHALL group candidates by `dialect`:
- in the operator's IPA dialect order;
- requesting and drawing only enabled dialects;
- with providers in their configured order within a dialect.

Each row SHALL show:
- the transcription with no `/…/`;
- a PoS badge from the candidate's `pos` list, highlighted when it matches
  the note's PoS and absent when there is none.

Use SHALL replace the transcription field.

#### Scenario: Turning a dialect off
- **WHEN** `north` is switched off in Settings → IPA
- **THEN** the IPA sheet shows no north group and no request for north candidates is made

#### Scenario: Use replaces
- **WHEN** the field holds `²tɑŋkən` and the operator Uses `¹tɑŋkən`
- **THEN** the field reads exactly `¹tɑŋkən`

### Requirement: The audio sheet renders links, then unassigned speakers, then dialects
The audio sheet SHALL render in this order:
1. a Links box with the enabled link providers from `/links`, each opening
   a new tab;
2. the Unassigned group (dict.cc speakers without a dialect);
3. the dialect groups in the audio dialect order.

Each row SHALL show the `transcript` once, a PoS badge as for transcription
candidates, and `senses` and place/voice muted. A superset recording SHALL be
visibly distinguishable.

#### Scenario: Links on top
- **WHEN** the audio sheet opens for `rett` with forvo and filmot enabled
- **THEN** the first box is Links with forvo and filmot, followed by Unassigned, followed by the dialect groups

### Requirement: Audio bytes are fetched on demand, except the Prefill pick
On opening the audio sheet, stabbur SHALL fetch the bytes of the Prefill pick
only. Any other row's bytes SHALL be fetched when its ▶ is pressed. A
superset row SHALL first request `/tts` for its own `transcript`.

#### Scenario: Clicking another row
- **WHEN** the sheet is open and the operator presses ▶ on a row that is not the Prefill pick
- **THEN** exactly one new audio fetch for that row is made, and none for the other rows

### Requirement: Audio and IPA Prefill pick by configured priority
Prefill SHALL pick, walking the configured dialect list (for audio,
Unassigned at its configured place) and then providers in order:
- audio: the first exact (non-superset) recording;
- IPA: the first non-partial candidate.

The render order SHALL NOT affect the pick.

#### Scenario: Unassigned rendered first, picked last
- **WHEN** default settings are used and dict.cc has an unassigned exact `rett` recording and pygmalion has east recordings
- **THEN** the Unassigned row is drawn above the east group, but Prefill attaches the first east pygmalion recording

### Requirement: Recording places sort biggest first inside a dialect
Inside a dialect group of the Audio and IPA sheets, rows SHALL be ordered by
the fixed place rank Oslo, Fredrikstad, Elverum · Trondheim, Malm · Tromsø,
Sandnessjøen, with unranked or empty places after them in smia's order.
Audio and IPA Prefill SHALL take places in the same rank within a dialect.

#### Scenario: East on ord
- **WHEN** the Audio sheet for a word with Oslo and Elverum recordings is open
- **THEN** inside the east group every Oslo row is above every Elverum row

### Requirement: A superset recording resolves to its own speaker
When the operator plays or uses a superset `/tts` candidate, stabbur SHALL
resolve it to the recording with the same transcript and the same speaker:
the same `voice` when the candidate has one, and otherwise the same
`dialect` and `place`. It SHALL NOT fall back to another speaker's recording.
Candidates of different speakers SHALL be loaded and cached separately.

#### Scenario: Two dict.cc speakers of one phrase
- **GIVEN** the Audio sheet for `gull` lists two dict.cc superset rows `et gull` with different voices
- **WHEN** the operator plays each
- **THEN** each plays a different recording

#### Scenario: The speaker's recording is missing
- **WHEN** the transcript's `/tts` answer holds no recording by the row's speaker
- **THEN** the row shows "Could not load that recording" and plays nothing
