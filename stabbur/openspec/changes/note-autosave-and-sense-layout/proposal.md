# Proposal

## Why

Three frictions in the note editor. With autosave on, edits are still lost when the operator leaves by phone Back or by opening another note, because the setting only covers Triage's Send to back, Skip and Previous. A long definition stays on one line and runs over the sense's ⋯ button, so the sense cannot be moved or deleted. Examples can move between senses, but not up or down within one.

## What Changes

- With autosave on, an existing note is saved shortly after each edit and whenever the operator leaves it, in the note editor and in Triage.
- Autosave never changes Draft/Ready, and never saves a note that was only opened.
- The Save button shows "Saving…" and then "Saved". No other visible addition unless a save fails.
- Long definitions and complements wrap, both when read and when edited.
- Examples move up and down within their own sense or Unsorted: from the ⋯ menu on the phone, by drag on desktop.

A new, never-saved note still needs its first Save.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `note-editor`: adds autosave, wrapping of long definitions, and reordering examples within one list.
- `operator-settings`: the existing autosave/manual preference now also governs saving while editing.

## Impact

- `stabbur/ui/ui.js`, `stabbur/ui/ui.css`. No server, schema or API change; the stored setting keeps its name and values.
- Notes already marked Ready autosave too, so an unfinished edit to one can be read by `notes-read-api` consumers.
- The default is already `autosave`, so this applies to anyone who has not chosen Manual.
