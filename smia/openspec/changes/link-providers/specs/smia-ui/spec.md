## MODIFIED Requirements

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
