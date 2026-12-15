# filmot-channels Specification

## Purpose

The operator's allowlist of YouTube channels that the `filmot_channels` link
provider scopes its search to: how channels are stored, added, named,
reordered and removed, and how the Settings-tab editor presents them.

## Requirements

### Requirement: The channel allowlist is stored, named and ordered
smia SHALL store a list of YouTube channels that `filmot_channels` searches.
Each entry SHALL carry the channel **id** (its primary key), a **name** (a
free-text label, possibly empty), an **enabled** flag, and a **position**
giving the list a stable display and URL order.

The list SHALL be editable without a restart: a change SHALL be reflected by
the next `/links` call.

#### Scenario: A stored channel survives a restart
- **WHEN** a channel is added and smia is restarted
- **THEN** the channel is still listed, with its name, enabled state and position

#### Scenario: An edit applies without a restart
- **WHEN** a channel is switched off and `/links` is called immediately after
- **THEN** the new `filmot_channels` URL omits that channel, with no restart in between

### Requirement: Channels are added by pasting what the operator already has
Adding a channel SHALL accept any of: a bare channel id (`UC` followed by 22
id characters), a `youtube.com/channel/<id>` URL, a `youtube.com/@<handle>`
URL, or a **filmot search URL** whose `channelID` parameter carries one or
more ids. Every id found SHALL be added; an id already in the list SHALL NOT
be duplicated.

Input carrying no resolvable channel SHALL be rejected with a message naming
what is accepted, and SHALL NOT create a row.

#### Scenario: A pasted filmot URL contributes its channels
- **WHEN** the operator pastes a filmot search URL whose `channelID` holds ten comma-separated ids
- **THEN** all ten are added, in the order they appear, and the list holds ten entries

#### Scenario: An already-listed channel is not duplicated
- **WHEN** the operator adds an id that is already in the list
- **THEN** the list is unchanged and the page says it is already listed

#### Scenario: Unusable input is refused
- **WHEN** the operator submits text containing no channel id or handle
- **THEN** no row is created and the page explains what forms are accepted

### Requirement: A channel's name is resolved on add, best effort
On add, smia SHALL attempt to resolve the channel's display name from the
channel page's `og:title` and store it as the entry's name. This fetch SHALL
happen **only when a channel is added** — never on a `/links` lookup, which
stays a pure function of the query and the stored list.

The resolution is **best effort**: a failed or blocked fetch SHALL leave the
name empty and SHALL NOT fail the add. A resolved name SHALL remain editable
by the operator, and an operator-typed name SHALL NOT be overwritten by a
later resolution.

#### Scenario: The name is filled in automatically
- **WHEN** the operator adds the channel `UCbrUYR892qBNQyY3DEqfTBg`
- **THEN** the entry's name becomes `Norsklærer Karense`

#### Scenario: A failed lookup still adds the channel
- **WHEN** the channel name cannot be read (the request fails, times out, or returns no `og:title`)
- **THEN** the channel is still added, with an empty name the operator can type into, and the page says the name could not be read

#### Scenario: A typed name wins
- **WHEN** the operator edits a channel's name and the list is reloaded
- **THEN** the typed name is shown, not a re-resolved one

### Requirement: Channels are managed over their own endpoints
smia SHALL expose the allowlist for reading, adding, editing (name and
enabled state), reordering and removal. Removal SHALL delete the entry
outright — switching a channel **off** is the way to keep an id without
searching it.

#### Scenario: Reading the list
- **WHEN** the channel list is requested
- **THEN** every stored channel is returned with its id, name, enabled state and position

#### Scenario: Removing is not the same as disabling
- **WHEN** a channel is removed
- **THEN** it is absent from a subsequent read, whereas a disabled channel is still present with `enabled: false`

### Requirement: The channel editor lives in the Settings tab
The `/smia/` page SHALL offer a channel editor showing, per channel, its
enabled checkbox, its editable name, its id, and a remove control — plus an
add field and a live count of how many channels of the total are searched.

The editor SHALL show the URL `filmot_channels` currently produces, so the
effect of a change is visible without leaving the page. When no channel is
enabled, it SHALL say that `filmot_channels` is not offered rather than
showing a URL.

#### Scenario: The generated URL is visible
- **WHEN** the operator opens the Settings tab with channels enabled
- **THEN** the page shows the `filmot_channels` URL carrying those channels' ids, and the unfiltered `filmot` URL beside it

#### Scenario: Switching every channel off
- **WHEN** the operator disables the last enabled channel
- **THEN** the page states that `filmot_channels` is not offered, and the count reads `0 of N`
