# smia-ui Specification

## Purpose
TBD - created by archiving change smia-ui-tts-polish. Update Purpose after archive.
## Requirements
### Requirement: Section order
The smia operator page SHALL present its sections in **two tabs**:

- **Overview** — Provider catalog, Manual try-it, Provider health, in that
  order (the order they already had).
- **Settings** — Filmot channels, then Speakers.

`Overview` SHALL be the tab shown on load. The tab control SHALL follow the
convention already used elsewhere in the ecosystem (`stabbur/ui/ui.css`,
`ore/ui/app.css`): a row of buttons carrying `aria-selected`, with the
selected one visually marked, rendered in smia's own palette.

*(Speakers moves out of the main flow with this change. It had sat between
Provider catalog and Manual try-it; it is configuration, not status, and it
now shares a tab with the channel editor, which is configuration too.)*

#### Scenario: Health below try-it
- **WHEN** the operator opens `/smia/`
- **THEN** the Provider health section appears below the Manual try-it section, both within the Overview tab

#### Scenario: Settings is a tab, not a section
- **WHEN** the operator opens `/smia/`
- **THEN** the Speakers and Filmot channels sections are not visible until the Settings tab is selected

#### Scenario: Switching tabs
- **WHEN** the operator selects the Settings tab
- **THEN** the Filmot channels and Speakers sections are shown, the Overview sections are hidden, and the Settings button carries `aria-selected="true"`

### Requirement: Inline playback in the try-it result
For a `tts` response, the try-it result SHALL render the pretty-printed JSON with a play control beside every line carrying a `sha256` value, and SHALL NOT render a separate list of audio players. The control SHALL fetch `GET /tts/{sha256}`, show a loading state, then play on activation, show a stop state while playing, and show an error state carrying the HTTP status when the fetch fails. At most one candidate SHALL play at a time. The control SHALL contribute no characters to a text selection of the result.

#### Scenario: Play a candidate inline
- **WHEN** a `tts` try-it returns three candidates and the operator clicks the control beside the second `sha256`
- **THEN** that candidate's audio plays and its control shows the stop state

#### Scenario: Copy stays clean JSON
- **WHEN** the operator selects the whole result and copies it
- **THEN** the clipboard text parses as JSON after the `HTTP 200` line, with no play glyphs

### Requirement: The try-it console offers every kind
The kind selector on `/smia/` SHALL list every kind the service registers, including `definitions` and `expressions`, and SHALL NOT list `examples`. Selecting a kind SHALL prefill a ready-to-send example body for that kind, and the provider picker SHALL offer that kind's providers only.

Selecting `definitions` or `expressions` SHALL prefill a body carrying `query`, `lang` and a `provider`, and no `lang_from` or `lang_to`. Results render as the pretty-printed JSON the console already shows for every data kind.

#### Scenario: Expressions is selectable, examples is not
- **WHEN** the operator opens `/smia/` and opens the kind selector
- **THEN** `expressions` and `definitions` appear, and `examples` does not

#### Scenario: Expressions body is prefilled
- **WHEN** the operator selects `expressions`
- **THEN** the request body box holds a valid `/expressions` body, and submitting it unchanged returns a 200

#### Scenario: Providers are per kind
- **WHEN** the operator selects `expressions`
- **THEN** the provider picker offers the `expressions` providers only (at least `ordbokene`)

#### Scenario: Translations no longer offers the dictionary providers
- **WHEN** the operator selects `translations`
- **THEN** the provider picker offers `bing`, `deepl` and `google` only

### Requirement: The try-it console has a PoS hint dropdown synced with the body
The try-it form SHALL show a "PoS hint" select beside Kind and Provider, offering "— none —" followed by every canonical PoS value in the vocabulary's order. It SHALL stay in two-way sync with the JSON request body:
- Choosing a value writes or overwrites the body's `pos`.
- Choosing "— none —" removes `pos`.
- Editing the body so that it parses updates the select: a canonical `pos` is shown, and an absent one shows "— none —".
- A non-canonical value shows "— none —" with a visible note that the server will reject it.

Selecting a kind SHALL prefill both the body and the select. The select SHALL be disabled with a note for `translations` (which refuses a hint), and hidden for `links` and `stt`. Layout and behaviour follow `mockups/smia-tryit-pos.html` 1-1; its floating MOCKUP tag and fake Send response are mockup chrome only.

#### Scenario: Prefilled hint
- **WHEN** the operator selects kind `definitions`
- **THEN** the body holds `"pos": "verb"` and the PoS select shows `verb`

#### Scenario: Remove the hint
- **WHEN** the operator chooses "— none —" in the PoS select
- **THEN** the body no longer contains a `pos` key, and sending it returns a 200

#### Scenario: Body edits drive the select
- **WHEN** the operator edits the body's `pos` to `adjektiv`, and then to `adj`
- **THEN** the select first shows `adjektiv`, then shows "— none —" with a note that `adj` is not a canonical PoS

#### Scenario: Not offered where refused
- **WHEN** the operator selects kind `translations`, then `links`
- **THEN** the PoS select is disabled with a note for `translations`, and hidden for `links`
