# note-editor

## Purpose

TBD — defines the operator-facing note editing surface: in-editor audio
playback/trim/replace, a raw-JSON view of the stored record alongside the
structured form, and PoS-driven inflection field prefill when creating a
word note.

## Requirements

### Requirement: Audio can be listened to, trimmed, and replaced from the editor
The system SHALL provide in-editor audio playback with a waveform whose
selection the operator drags to set `audio_sel_ms`. The selection SHALL be
shown in milliseconds, with the total duration and the audio's source.

Two controls SHALL replace a note's audio:
- **Upload file** stores a chosen file through the existing blob upload.
- **Use URL from clipboard** reads the clipboard on that click and captures
  the audio at the URL found there, through the existing link capture.

When the clipboard cannot be read or holds no URL, the system SHALL say so
and change nothing. The system SHALL NOT offer a free-text audio-link input.

#### Scenario: Adjusting a trim range
- **WHEN** the operator drags a selection edge on the waveform
- **THEN** `audio_sel_ms` updates to match, the ms readout updates, and playback plays exactly the selected range

#### Scenario: Replacing audio from the clipboard
- **GIVEN** the clipboard holds a direct mp3 URL
- **WHEN** the operator clicks "Use URL from clipboard"
- **THEN** the audio at that URL is captured and becomes the note's audio, and no URL text box was shown at any point

#### Scenario: Clipboard without a URL
- **GIVEN** the clipboard holds plain text that is not a URL
- **WHEN** the operator clicks "Use URL from clipboard"
- **THEN** a message says the clipboard holds no URL, and the note's audio is unchanged

#### Scenario: Replacing audio
- **WHEN** the operator uploads a new audio file for a note
- **THEN** the new file is stored via the existing blob-upload endpoint and the note's `audio_blob` references it, and the previous blob is left untouched in storage

### Requirement: Creating a word note prefills inflection fields by part of speech
The system SHALL present the correct set of inflection fields for the
selected part of speech immediately upon selection, rather than a blank or
generic field for the operator to shape by hand.

#### Scenario: Selecting "verb" while creating a word note
- **WHEN** the operator selects `pos=verb` on the new-note form
- **THEN** the infinitiv/presens/preteritum/perfektum fields appear, empty
  and ready to fill, with no other PoS's fields shown

### Requirement: Transcription, translations, and audio fields offer provider-sourced suggestions
The system SHALL provide a combined suggest control next to the
transcription field, the translations list, and the audio panel — a toggle
that opens an accordion directly beneath/alongside the field it feeds, fused
with a live, editable query field showing the value about to be used,
defaulting to the note's `lemma` and falling back to `text` when no lemma is
set. The accordion lists one row per currently configured provider for that
kind, and letting the operator copy a chosen candidate into the note with
one action. For a TTS provider that has no automatable lookup and instead
returns a link to its own site for a human to check by hand, the audio panel
SHALL show that link and accept a pasted-back result (a direct audio URL, or
a YouTube URL with a timecode) instead of reporting it as a plain lookup
failure. The audio query SHALL additionally strip a leading bare indefinite
article or infinitive marker (`en`/`et`/`ei`/`å`) before querying, the same
transform the examples query already applies — one shared derivation, not
two independently-maintained ones.

A transcription provider's answer SHALL be read according to the `mode`
discriminator on its response, which has two arms: a whole-phrase answer
carrying a flat candidate list, and a per-word answer carrying one entry
per token. A response that carries no `mode` SHALL be read as a
whole-phrase answer, so an older enrichment service remains readable.

#### Scenario: Suggesting a transcription
- **WHEN** the operator opens the transcription field's suggest control
- **THEN** a panel opens beneath it showing one row per configured IPA
  provider, each with its candidate(s) and a "Use" button that writes the
  chosen candidate into the transcription field

#### Scenario: A whole-phrase transcription answer
- **WHEN** a provider answers a transcription lookup with a whole-phrase
  result
- **THEN** its candidates are listed exactly as a single-word result's are,
  each with its variety where the provider reports one, and using one writes
  that transcription into the field

#### Scenario: A per-word transcription answer
- **WHEN** a provider has no whole-phrase entry for a multi-word query and
  answers per word instead
- **THEN** the row shows one group per token, in the order the tokens were
  looked up, each listing that token's own candidates with their own "Use"
  action

#### Scenario: A token the provider has no entry for
- **WHEN** a per-word answer includes a token with no candidates
- **THEN** that token is still shown, in its input position, marked as
  having no entry — it is not omitted from the breakdown and does not cause
  the row to report overall failure

#### Scenario: Suggesting audio
- **WHEN** the operator opens the audio panel's suggest control
- **THEN** a panel opens showing one row per configured TTS provider with its
  candidate(s), and using one attaches the resulting stabbur-stored audio to
  the note (per the `smia-enrichment` capability's TTS handling)

#### Scenario: Query defaults to lemma, falls back to text
- **WHEN** a `type=word` note has both `lemma` and `text` set, and the
  operator opens any suggest control
- **THEN** the query field shows and uses `lemma`, not `text`; for a note
  with no `lemma` set (or a non-`word` type, which never has one), the query
  field shows and uses `text`

#### Scenario: Editing the shared query before or after opening
- **WHEN** the operator edits a suggest control's query field and presses
  Enter
- **THEN** every provider in that panel is queried (or re-queried) with the
  edited value, whether the panel was already open or still closed

#### Scenario: Previewing a TTS candidate before using it
- **WHEN** the operator is shown a TTS candidate in the audio suggest panel
- **THEN** they can play that candidate's audio before deciding whether to
  use it, on both the new-note and existing-note forms, without that
  playback requiring the candidate to already be stored as the note's
  attached audio

#### Scenario: A manual-link provider's row
- **WHEN** a TTS provider's row (e.g. `forvo` or `filmot`) returns a link to
  its own site rather than a playable candidate
- **THEN** the row shows an "Open ↗" link to that site and an input for the
  operator to paste back what they found there, instead of a "no entry
  found" message

#### Scenario: Pasting back a Forvo link
- **WHEN** the operator pastes a direct audio URL into the `forvo` row and
  submits it
- **THEN** the resulting stabbur-stored audio is attached to the note, and
  the existing trim control is available on it exactly as for any other
  attached audio

#### Scenario: Pasting back a filmot/YouTube link
- **WHEN** the operator pastes a YouTube URL with a timecode into the
  `filmot` row and submits it
- **THEN** the resulting short audio clip is attached to the note, and the
  existing trim control is available on it for the operator to narrow down
  further — **known-blocked as of 2026-11-02**: this path is implemented but
  still failing against real YouTube after several rounds of live
  debugging (see `openspec/changes/archive/2026-11-02-manual-link-audio-capture/tasks.md`
  task 6.3 for the full history); only the Forvo scenario above is currently
  confirmed working

#### Scenario: A note's derived query still carries its leading article when suggesting audio
- **WHEN** the operator opens the audio suggest control on a note whose
  derived query (its `lemma`, or `text` with no lemma set) begins with a
  bare `en`, `et`, `ei`, or `å` token
- **THEN** that leading token is stripped before any TTS provider is queried

### Requirement: An assembled phrase transcription is offered only when the provider supplies one, and is never fabricated
The system SHALL offer an assembled whole-phrase transcription only when
the enrichment service itself supplies one, and SHALL NOT concatenate a
per-word answer's tokens to manufacture one when it does not. When no
assembled string is supplied, the only transcription actions offered SHALL
be per-token ones.

The enrichment service supplies that assembled string **only** when every
token resolved to exactly one candidate; its absence is that service's
explicit signal that assembling the phrase would require a choice it
declines to make on the caller's behalf.

The system SHALL additionally distinguish an assembled string from a
whole-phrase lookup in the way it is presented, rather than showing the two
identically, because an assembled string is a sequence of citation forms
rather than a recorded pronunciation of the phrase.

#### Scenario: Every token resolved to exactly one candidate
- **WHEN** a per-word answer supplies an assembled whole-phrase string
- **THEN** the panel offers it as a single action that fills the
  transcription field, labelled as assembled from the individual words
  rather than as the phrase's recorded pronunciation

#### Scenario: A token resolved ambiguously or not at all
- **WHEN** a per-word answer supplies no assembled string, because some
  token has no candidates or more than one
- **THEN** the panel offers no whole-phrase fill at all, and the operator
  fills the field from individual tokens or by typing it

#### Scenario: The system does not assemble on its own
- **WHEN** a per-word answer supplies no assembled string
- **THEN** the system does not join the tokens' transcriptions to
  manufacture one, even where exactly one candidate happens to be
  selectable per token

### Requirement: Suggestions fire only on explicit operator action
The system SHALL NOT fire any provider lookup automatically as the operator
types; every lookup SHALL be the direct result of the operator opening a
suggestion panel or pressing a per-provider retry control.

#### Scenario: Typing into the text field
- **WHEN** the operator edits the note's `text` or `lemma` field
- **THEN** no provider lookup is triggered until the operator explicitly
  clicks a "Suggest" control

### Requirement: Each provider row's query is independently editable and retriable
The system SHALL default every provider's query within a panel to that
panel's shared query field, but SHALL let the operator reveal and edit a
per-provider override to re-fire just that row — so a provider with no
entry for the shared query can be retried against a different input without
affecting other providers' rows. The per-provider override input SHALL be
hidden by default, revealed only via an explicit per-row action, so the
common case (every provider sharing one query) has no extra visible
controls.

When revealed, the override SHALL be prefilled with the panel's shared
query by default, so that adjusting the shared query for one provider does
not require retyping it. The system SHALL allow this to be configured to
open empty instead.

#### Scenario: Retrying a provider with a different input
- **WHEN** a provider's row shows no result for the shared query, the
  operator reveals that row's override, edits it, and retries
- **THEN** only that provider is re-queried with the edited input; other
  providers' rows and results are unaffected

#### Scenario: Override opens prefilled by default
- **WHEN** the operator reveals a provider row's override with the default
  configuration
- **THEN** it contains the panel's current shared query, ready to be
  adjusted

#### Scenario: Override configured to open empty
- **WHEN** the operator has configured overrides to open empty and reveals
  a provider row's override
- **THEN** it is empty with a placeholder, reading as a different input
  rather than a copy

#### Scenario: Collapsing an override falls back to the shared query
- **WHEN** a provider row's override is revealed, then the operator
  collapses it again without having retried
- **THEN** that row's next retry uses the panel's shared query value, not a
  stale override — regardless of what the override had been prefilled with

### Requirement: Noun inflection fields are grouped by article, singular, and plural
The system SHALL render a `substantiv` note's inflection fields as three
grouped rows — `article` alone on its own row, `sg_indef`/`sg_def` together
on a second row, and `pl_indef`/`pl_def` together on a third row — rather
than one field per row. This grouping SHALL apply identically wherever the
noun's inflection fields are shown: the note form itself, and any
suggestion-panel paradigm table for a `substantiv` candidate.

#### Scenario: Viewing a noun's inflection fields on the note form
- **WHEN** the operator is editing or creating a `pos=substantiv` note
- **THEN** `article` appears alone on its own row, `sg_indef`/`sg_def` appear
  together on a second row, and `pl_indef`/`pl_def` appear together on a
  third row

#### Scenario: Viewing a noun paradigm candidate in the suggestion panel
- **WHEN** a provider's inflection paradigm for a `substantiv` candidate is
  shown in the suggestion panel
- **THEN** its paradigm cells are grouped into the same three rows as the
  note form's own noun fields

### Requirement: Inflection paradigms are looked up read-only, for manual copy
The system SHALL provide a combined suggest control — the same toggle +
live, editable shared query + progressive-disclosure per-provider overrides
used for transcription/translations/audio — for inflections, positioned
below the note's own inflection fields rather than above them, opening a
panel showing each configured provider's full paradigm as its own table,
with each form individually copyable, and SHALL additionally let the
operator fill a form directly into its matching inflection field on the
note with one click, when that field exists for the note's current part of
speech. The system SHALL additionally offer a single action per candidate
that applies the whole paradigm — setting the note's part of speech when the
note has none, then filling every form that has a matching field — so that a
paradigm is usable on a note whose part of speech is not yet set. That
action SHALL NOT change a part of speech the note already carries. A
paradigm's forms SHALL be ordered the same way the note's own inflection
fields are ordered, regardless of what order a provider's response happens
to list them in. The system SHALL NOT auto-fill the note's inflection fields
from a lookup on its own — every fill remains an explicit operator action.

#### Scenario: Looking up inflections
- **WHEN** the operator opens the inflections suggest control
- **THEN** a panel opens, positioned below the note's inflection fields,
  showing every configured inflections provider's paradigm as a separate
  table, matching the note's current part-of-speech shape where the
  provider's data supports it

#### Scenario: Copying a form
- **WHEN** the operator clicks a form's copy action in a provider's paradigm
  table
- **THEN** that form is copied for pasting anywhere; the note's inflection
  fields are not modified automatically

#### Scenario: Filling a form directly into its field
- **WHEN** the operator clicks a form's "Fill" action in a provider's
  paradigm table, and the note's current part-of-speech has a matching
  inflection field for that paradigm key
- **THEN** that field on the note form is set to the provider's value
  immediately, without affecting any other inflection field

#### Scenario: Applying a whole paradigm to a note with no part of speech
- **WHEN** the operator applies a provider's whole candidate on a note that
  has no part of speech, and the provider reported one
- **THEN** the note's part of speech is set to the reported value, its
  inflection fields for that part of speech become available, and every
  reported form with a matching field is filled

#### Scenario: Applying a whole paradigm never overrides an existing part of speech
- **WHEN** the operator applies a provider's whole candidate on a note that
  already has a part of speech
- **THEN** the note's part of speech is left exactly as it was, and only the
  forms with matching fields are filled

#### Scenario: A provider reporting no part of speech
- **WHEN** the operator applies a whole candidate whose provider reported no
  part of speech, on a note that has none
- **THEN** no part of speech is invented, and no inflection field is filled,
  because none exists to fill

#### Scenario: Fill is unavailable for a non-matching field
- **WHEN** a provider's paradigm includes a key that has no corresponding
  field for the note's current part of speech
- **THEN** only the copy action is offered for that cell, not a fill action

#### Scenario: Providers disagree
- **WHEN** two providers report different forms for the same paradigm slot
- **THEN** the panel surfaces the disagreement rather than silently picking
  one provider's answer, and filling from one provider does not prevent
  filling a different field from a different provider afterward

#### Scenario: A paradigm's forms follow the note's own field order
- **WHEN** a provider's response lists a verb paradigm's forms in some order
  other than infinitiv/presens/preteritum/perfektum (the note form's own
  order)
- **THEN** the panel still displays them in infinitiv/presens/preteritum/
  perfektum order, not whatever order the provider's response used

### Requirement: Suggestion panels work on both new and existing notes
The system SHALL make every suggestion panel — including the audio (TTS)
panel — available on the new-note form and the existing-note editor alike,
driven only by the form's current in-progress values — never requiring the
note to already be saved. On the new-note form, using a TTS candidate SHALL
attach the resulting audio to the note at creation time, as part of the same
save action, rather than requiring the note to be created first and audio
attached in a separate step. The new-note form's manual audio-upload control
SHALL present and behave the same way as every provider's "Use" action —
uploading immediately on click rather than deferring until the note is
saved — so the operator gets the same immediate preview regardless of
whether the audio came from a suggestion or a manual upload.

#### Scenario: Suggesting on an unsaved note
- **WHEN** the operator is filling in the new-note form and has not yet saved
- **THEN** every suggestion panel is available and uses the form's current
  field values as its default query, exactly as it would on an existing note

#### Scenario: Using a TTS candidate while creating a new note
- **WHEN** the operator clicks "Use" on a TTS candidate while filling in the
  new-note form, then saves the note
- **THEN** the created note already has that candidate's audio as its
  `audio_blob`, with no additional attach step required after save

#### Scenario: Using the manual-upload control while creating a new note
- **WHEN** the operator picks a file in the new-note form's manual-upload
  control and clicks its "Use" action
- **THEN** the file is uploaded immediately and previewable before saving,
  the same as any other provider's "Use" action

#### Scenario: Choosing both a suggested candidate and a manually uploaded file
- **WHEN** the operator both uses a TTS suggestion and separately uses the
  manual-upload control before saving a new note
- **THEN** whichever action happened most recently is what the created note's
  `audio_blob` reflects

### Requirement: A note with stored audio offers a text suggestion transcribed from it
The system SHALL show a "Propose from audio" control on the existing-note
editor whenever the note has `audio_blob` set, opening an accordion with one
row per configured `stt` provider, each showing that provider's transcribed
text and a "Use" button that writes it into the `text` field. This control
SHALL NOT appear on the new-note form or on a note with no stored audio.

#### Scenario: Note has audio
- **WHEN** the operator opens a note that has `audio_blob` set
- **THEN** a "Propose from audio" control is available, and opening it fires
  a transcription request per configured `stt` provider against that note's
  stored audio

#### Scenario: Note has no audio
- **WHEN** the operator opens a note with no `audio_blob`
- **THEN** no "Propose from audio" control is shown

#### Scenario: Using a transcription on an empty text field
- **WHEN** the operator clicks "Use" on a provider's transcription and the
  note's `text` field is currently empty
- **THEN** the transcription is written into `text` immediately, with no
  confirmation prompt

#### Scenario: Using a transcription over existing text
- **WHEN** the operator clicks "Use" on a provider's transcription and the
  note's `text` field already has a non-empty value
- **THEN** the operator is asked to confirm before the existing value is
  overwritten

### Requirement: Each suggestion kind draws its query from one named field
The system SHALL source each suggestion kind's default query from exactly
one of the note's fields, with no fallback between fields: inflection
lookups SHALL use `lemma`, and transcription, translation, and audio
lookups SHALL use `text`.

The system SHALL NOT apply any further transformation to the chosen field's
value before sending it — in particular it SHALL NOT strip a leading
Norwegian article or infinitive marker, which is the enrichment service's
concern where it applies at all.

#### Scenario: Inflections use the lemma
- **WHEN** a `type=word` note has `text = "legge til"` and `lemma = "legge"`,
  and the operator opens the inflections suggest control
- **THEN** the query shown and used is `"legge"`

#### Scenario: Transcription, translations, and audio use the text
- **WHEN** that same note's transcription, translations, or audio suggest
  control is opened
- **THEN** the query shown and used is `"legge til"`, not the lemma

#### Scenario: An empty field is not substituted
- **WHEN** a kind's source field is empty
- **THEN** the query is empty, and the system does not silently fall back to
  a different field

### Requirement: A word note's lemma follows its text until the operator edits it
The system SHALL keep a word note's `lemma` synchronised with its `text` as
the operator types, without requiring any explicit action. The derivation
strips a leading article or infinitive marker (`en`, `ei`, `et`, `å`) and a
trailing particle (`til`, `ut`, `opp`, `i`, …) and keeps what is between:
`"å legge til"` gives `"legge"`, and `"skynde seg"` gives `"skynde seg"`,
because `seg` is not a particle.

CORRECTION, 2026-11-22: this requirement used to say "the first
whitespace-separated token", which was never what the code did — the
stopword derivation shipped with `lemma-first-suggestions` and the sentence
was not updated with it. Found by the tester for this change, on a note
whose text is `"skynde seg"`. The behaviour is right; only the sentence was
wrong, so the sentence changed. Once the operator edits `lemma` directly,
the system SHALL stop synchronising it for that note and SHALL preserve the
operator's value. Loading a different note SHALL clear that state, so the
next note begins synchronised again.

The same derivation SHALL run when a note is **opened**, in every editor
context — the triage belt, a note opened from the Notes list, and New note —
whenever the stored lemma is empty or still equal to the raw text. A derived
lemma SHALL count as an unsaved edit, so that saving the note persists it.

Prefill SHALL derive the lemma itself, as its first step, when the lemma is
still empty — so that pressing Prefill is never refused for want of a lemma.

#### Scenario: Typing a multi-word text
- **WHEN** the operator types `"legge til"` into `text` on a word note whose
  lemma they have not edited
- **THEN** `lemma` reads `"legge"`

#### Scenario: A multi-word text with nothing to strip
- **WHEN** the operator types `"skynde seg"` into `text` on a word note whose
  lemma they have not edited
- **THEN** `lemma` reads `"skynde seg"` — the whole phrase, not its first word

#### Scenario: The operator overrides the lemma
- **WHEN** the operator edits `lemma` by hand and then continues editing
  `text`
- **THEN** `lemma` keeps the operator's value and is no longer changed by
  `text`

#### Scenario: A new note starts synchronised again
- **WHEN** the operator has overridden `lemma` on one note and then loads or
  begins a different note
- **THEN** that note's `lemma` synchronises from its own `text` as normal

#### Scenario: Opening a stored note without a lemma
- **GIVEN** a stored note with `text = "legge til"` and `lemma` empty
- **WHEN** the operator opens it from the Notes list
- **THEN** `lemma` reads `"legge"` immediately, and Save is offered as an unsaved change

#### Scenario: An operator-set lemma survives opening
- **GIVEN** a stored note with `text = "legge til"` and `lemma = "å legge"`
- **WHEN** the operator opens it from the Notes list
- **THEN** `lemma` still reads `"å legge"` and nothing is marked unsaved

#### Scenario: Prefill with an empty lemma
- **GIVEN** a note whose lemma field has been cleared by the operator
- **WHEN** they press Prefill
- **THEN** the lemma is derived from the text first, and the inflection and part-of-speech lookups run with it

### Requirement: The new-note form is cleared between notes
The system SHALL clear the new-note form completely once a note has been
created from it, and whenever the operator returns to it — every field, every
suggest control's query and edited-state, any audio chosen from a suggestion
but not yet saved, and any selected upload file.

#### Scenario: Creating a second note after a first
- **WHEN** the operator saves a new note and then returns to the new-note
  form
- **THEN** every field is empty, with none of the previous note's values
  present

#### Scenario: Pending suggested audio does not carry over
- **WHEN** the operator used a TTS suggestion on the new-note form, saved
  the note, and returned to the form
- **THEN** no audio is pending attachment to the next note

### Requirement: Suggestion panels do not outlive the note they were opened for
The system SHALL collapse every suggestion panel and discard its rendered
contents whenever a different note is loaded into a form, so that no panel
ever displays candidates looked up for a different note.

#### Scenario: Opening a second note after suggesting on a first
- **WHEN** the operator opens suggestion panels on one note and then
  navigates to another
- **THEN** every panel on the newly loaded note is collapsed, and reopening
  one performs a fresh lookup rather than showing the previous note's
  candidates

#### Scenario: Panels start closed on the new-note form
- **WHEN** the operator begins a new note
- **THEN** every suggestion panel is closed and empty

### Requirement: Every provider in a panel can be re-run from a visible control
The system SHALL provide a visible control on each suggest control that
re-queries every provider in that panel with the control's current query,
without the operator having to collapse and reopen the panel. The panel
SHALL remain open across the re-run.

#### Scenario: Re-running after editing the shared query
- **WHEN** the operator edits a suggest control's query and activates its
  re-run control
- **THEN** every provider in that panel is queried again with the edited
  value and the panel stays open throughout

### Requirement: An explicitly re-run lookup bypasses the cached answer
The system SHALL request a fresh provider lookup, bypassing the enrichment
service's cached result, when the operator explicitly re-runs a panel or
retries a single provider row. Opening a panel for the first time SHALL NOT
bypass the cache.

Without this, re-running an unchanged query would return the cached answer
and appear to the operator to have done nothing.

#### Scenario: Re-running an unchanged query
- **WHEN** the operator activates a panel's re-run control without changing
  the query
- **THEN** the providers are consulted again rather than the previous
  answers being redisplayed from cache

#### Scenario: Opening a panel normally
- **WHEN** the operator opens a suggestion panel for the first time on a
  note
- **THEN** a cached answer is acceptable and no cache bypass is requested

### Requirement: The context field offers provider-sourced example sentences
The note's examples field SHALL be a list of separate rows, one plain
Norwegian sentence each. The operator can edit, add and remove each row
individually.

The examples suggest button SHALL open the examples sheet:
- querying with the note's text
- showing one box per configured examples provider

Using a candidate SHALL add it as a new row. It SHALL NOT join it to an
existing one.

Candidates SHALL be presented as Norwegian sentences only. The system SHALL
NOT pair an example with a translation, or present one as a translation
candidate.

#### Scenario: Suggesting a context sentence
- **WHEN** the operator opens the examples suggest button
- **THEN** a sheet opens with one box per configured examples provider, each listing candidate sentences with their context line and a Use action

#### Scenario: Using an example adds a row
- **GIVEN** a note with one example
- **WHEN** the operator uses an example candidate
- **THEN** the note shows two separate example rows, and the first is unchanged

#### Scenario: The query comes from the note's text
- **WHEN** the operator opens the examples sheet on a note with `text = "legge til"`
- **THEN** the query shown and used is `"legge til"`

#### Scenario: A provider with no examples
- **WHEN** a configured provider has no example for the queried word
- **THEN** that provider's box reports "Nothing for" the query rather than an error, and the other boxes are unaffected

#### Scenario: Examples are not translated
- **WHEN** any example candidate is shown
- **THEN** no translation of it is displayed or requested

### Requirement: An example candidate shows the provenance its provider reports
The system SHALL display, for each example candidate, the sense it
illustrates and the sub-source it came from, where the provider reports
them, so the operator can distinguish a lexicographer's example filed under
a definition from a naturally-occurring sentence found in a corpus.

Both are optional, and a provider omits either where it has nothing
meaningful to report. The system SHALL show each only when present, and
SHALL NOT substitute a placeholder for an absent one — an example with no
sense is a complete answer, not missing data.

#### Scenario: A dictionary provider's candidate
- **WHEN** a provider returns an example filed under a particular
  definition and reports that sense
- **THEN** the candidate is shown with the sense it illustrates

#### Scenario: A corpus provider's candidate
- **WHEN** a provider returns a sentence drawn from one of its datasets and
  reports which
- **THEN** the candidate is shown with that sub-source named

#### Scenario: A provider reports neither
- **WHEN** a provider returns a candidate with no sense and no sub-source
- **THEN** only the sentence is shown, with no placeholder or empty label
  in place of the missing fields

### Requirement: The number of example candidates requested is an operator control
Three operator controls SHALL govern example lookups:

- **Providers to ask** (N): how many of the enabled examples providers, in
  the operator's order, prefill uses.
- **Sentences per provider** (M): how many sentences prefill takes from each
  of them.
- **Sentences in the suggestion sheet** (K, with M ≤ K): how many sentences
  each enabled examples provider is **asked for**.

Every examples lookup, whether started by prefill or by opening the sheet,
SHALL request K from each provider, so one answer serves both and opening
the sheet after a prefill asks no provider again. Prefill SHALL take the
first M of each of the first N enabled providers' answers, in provider
order, de-duplicated across providers. A provider that returns fewer than M
sentences SHALL contribute what it has, and the shortfall SHALL NOT be
backfilled from any other provider. The result is therefore at most N × M
sentences. The sheet SHALL list up to K sentences per provider.

Because the requested count forms part of the lookup's cache identity,
changing K SHALL be treated as a new lookup rather than an expansion of the
previous one.

#### Scenario: A full grid
- **GIVEN** Providers to ask is 2, Sentences per provider is 3, and both of the first two enabled providers return at least three sentences
- **WHEN** the operator prefills a note with no examples
- **THEN** the note has six example rows: three from the first provider, then three from the second, in that order

#### Scenario: A short provider is not backfilled
- **GIVEN** the same settings, and the first provider returns one sentence while the second returns five
- **WHEN** the operator prefills
- **THEN** the note has four example rows: the one from the first provider and three from the second

#### Scenario: Providers beyond N are not used by prefill
- **GIVEN** Providers to ask is 1 and three providers are enabled
- **WHEN** the operator prefills examples
- **THEN** only the first enabled provider's sentences are used

#### Scenario: The sheet shows more than prefill takes
- **GIVEN** Providers to ask 5, Sentences per provider 2, Sentences in the suggestion sheet 5
- **WHEN** the operator prefills a note and then opens the Examples sheet
- **THEN** the note gained at most two sentences per provider, and each provider box in the sheet lists up to five, without any new examples request being made when the sheet opens

#### Scenario: Asking for more
- **WHEN** the operator raises Sentences in the suggestion sheet and opens the sheet on a note again
- **THEN** each provider is queried again for that many candidates, as a fresh lookup

### Requirement: The part-of-speech field offers provider-sourced suggestions
The system SHALL provide a suggest control next to the note's part-of-speech
field, following the same combined toggle + live editable shared query
pattern used by the transcription, translations, audio and inflections
controls, defaulting its query to the note's `lemma` and falling back to
`text`. Applying a suggested part of speech SHALL replace whatever value the
field currently holds.

#### Scenario: Suggesting a part of speech for a note that has none
- **WHEN** the operator opens the part-of-speech suggest control on a note
  with no part of speech, and the provider reports one
- **THEN** the reported value is offered, and applying it sets the note's
  part of speech

#### Scenario: Explicitly replacing an existing part of speech
- **WHEN** the note already has a part of speech, and the operator opens the
  part-of-speech suggest control and applies a different reported value
- **THEN** the note's part of speech is replaced with the applied value

#### Scenario: The provider's answer disagrees with the note
- **WHEN** the provider reports a part of speech different from the one the
  note already carries
- **THEN** both are shown, so the operator sees the disagreement before
  choosing

#### Scenario: No lookup without an explicit action
- **WHEN** the operator edits the note's `text` or `lemma`
- **THEN** no part-of-speech lookup is fired until the operator opens the
  control or presses a retry

### Requirement: A reported word class outside the supported set is shown but not offered
The system SHALL display a provider's reported word class even when it has
no equivalent among the parts of speech the system supports, and SHALL NOT
offer to apply a value outside that set.

#### Scenario: A pronoun or determiner
- **WHEN** the provider reports a word class that the system has no
  equivalent for
- **THEN** the reported class is shown as the provider's own answer, with no
  action offered to apply it

#### Scenario: A word class with a direct equivalent
- **WHEN** the provider reports a word class that maps onto one of the
  supported parts of speech
- **THEN** the mapped value is offered for applying

### Requirement: Translation candidates are tagged by language and always add a row
The system SHALL query each of the operator's configured target languages
using **that language's own provider order**. The translations sheet SHALL be
grouped **by provider only**: one box per provider, in the order the
providers first appear across the configured languages, each box listing that
provider's candidates for **every target language it is enabled for** and
naming those languages in its header. Within a box, candidates SHALL be
grouped by language in the operator's target-language order. Every candidate
SHALL carry a tag naming its language. Target languages come only from
Settings, which keeps its own per-language ordering lists. The sheet SHALL
NOT offer its own control for adding a language.

*(Operator decision, 2026-11-23, superseding stabbur-editor-fixes D4's
per-language grouping in the SHEET: one provider, one box, languages inside
it. D4's per-language provider ORDER and its per-language lists in Settings
are unchanged.)*

A provider value containing `/` SHALL be offered as separate alternative
candidates, one per part, whether or not the slash has spaces around it. Each
part SHALL be trimmed; a part that is empty after trimming SHALL be dropped,
and a value that yields no part SHALL be offered unchanged. Duplicate parts
within one provider's answer SHALL collapse to one candidate.

Using a translation candidate SHALL always add a new translation row with
that candidate's language and text. It SHALL NEVER extend an existing row's
text. No merge-mode preference exists.

#### Scenario: Candidates carry their language
- **GIVEN** Settings lists target languages en and de
- **WHEN** the operator opens the translations sheet
- **THEN** each provider has exactly one box, its header names en and de, and its rows are tagged with the language each belongs to

#### Scenario: A provider enabled for one language only
- **GIVEN** `google` is enabled for en and switched off for de
- **WHEN** the operator opens the translations sheet
- **THEN** google's box names only en and lists no de candidate

#### Scenario: A language with no provider
- **GIVEN** no provider is enabled for de
- **WHEN** the operator opens the translations sheet
- **THEN** the sheet says so and names de, rather than showing an empty group

#### Scenario: A slash without spaces is two candidates
- **WHEN** a provider answers `"hurry/rush"` for English
- **THEN** the sheet offers `"hurry"` and `"rush"` as two separate English candidates, and offers no candidate reading `"hurry/rush"`

#### Scenario: A slash with spaces is two candidates
- **WHEN** a provider answers `"hurry / rush"` for English
- **THEN** the sheet offers `"hurry"` and `"rush"` as two separate English candidates

#### Scenario: Using a second translation for the same language
- **WHEN** the note already has the English translation "get going" and the operator uses the English candidate "get under way"
- **THEN** a second English row "get under way" is added and the first row still reads exactly "get going"

#### Scenario: No slash-joined text is ever produced
- **WHEN** the operator uses any number of translation candidates
- **THEN** no translation row's text contains a slash that the operator did not type

### Requirement: forvo and filmot are external links, not inputs
The audio sheet SHALL list forvo and filmot only as small "Open elsewhere"
links at its bottom:
- in their Settings order
- each opening the provider's search for the current query in a new tab

Neither SHALL show an input field.

#### Scenario: External links at the bottom
- **WHEN** the audio sheet opens
- **THEN** the pygmalion and dict_cc boxes come first, and forvo and filmot appear below them as links with no input fields

### Requirement: An examples provider's count can be overridden in the sheet for one note
In the Examples sheet, the per-provider row opened from a provider's query pill SHALL carry,
beside the query input, a **count stepper** (1–10) starting at the sheet
sentence count. Changing it and re-running (the row's
rerun button or Enter) SHALL re-ask **only that provider** for that many
sentences, using that row's query. Other providers' boxes SHALL be
unaffected.

While a provider's count differs from the sheet sentence count, its
collapsed pill SHALL show the count (e.g. `✎ query · 8`, or
`“komme” · 8` alongside a query override). The row's **Reset** SHALL return
both the query and the count to the shared values.

The override is ad hoc: it SHALL NOT be stored in settings, SHALL NOT
affect prefill, and SHALL be forgotten when the note is closed or left.

#### Scenario: Asking one provider for more
- **GIVEN** the sheet sentence count is 5 and the Examples sheet is open
- **WHEN** the operator opens leipzig's query row, raises its count to 8 and presses rerun
- **THEN** leipzig's box lists up to eight sentences, every other box is unchanged, and leipzig's pill shows `· 8`

#### Scenario: Reset
- **WHEN** the operator presses Reset in that row
- **THEN** leipzig's pill no longer shows a count, and its box is asked again with the shared query and the sheet count

#### Scenario: Forgotten with the note
- **GIVEN** leipzig's count was overridden to 8 on one note
- **WHEN** the operator moves to the next note and opens its Examples sheet
- **THEN** leipzig is asked for the sheet sentence count and its pill shows no count

### Requirement: An example candidate already on the note is marked
In the Examples sheet, a candidate that matches a sentence the note already holds (by the same loose comparison prefill uses) SHALL be shown
with a disabled action reading **On note** instead of Use. Using a candidate SHALL
turn it to On note at once, and removing that example from the note SHALL
make it usable again.

#### Scenario: Marked on open
- **GIVEN** a note holding the example `Hun kom seg ut av sengen.`
- **WHEN** the operator opens the Examples sheet and a provider returns that sentence
- **THEN** its row shows On note, disabled

#### Scenario: Use then remove
- **WHEN** the operator presses Use on a candidate and then deletes that example row from the note
- **THEN** the candidate shows On note after Use, and Use again after the delete

### Requirement: The editor shows only the fields of the note's type
The editor SHALL show, for each note type, exactly the fields that
`notes-schema` "Each note type carries its own set of fields" assigns to it.
This applies on desktop and phone:
- the Word section/tab (headword, part of speech, inflections) only on `word`;
- the IPA field on every type except `grammar`;
- the senses and unsorted examples only on `word` and `expression`;
- the machine Translations field on every type except `word`;
- the Grammar section/tab only on `grammar`.

A section with no fields for the type SHALL NOT be shown, not even empty.

#### Scenario: A grammar note
- **WHEN** a grammar note is opened
- **THEN** no Word section, no IPA field, no senses and no examples are shown; Audio, Translations and the grammar rule are

#### Scenario: Switching type in the editor
- **WHEN** the type pill of an open word note with senses is switched to `listening`
- **THEN** the Word section and the senses disappear, Translations appears, and switching back to `word` shows the same senses again

### Requirement: A word note's Prefill passes an inflection gate
On a word note, Prefill SHALL first query `/inflections` with the note's
text as written and show smia's candidates in the inflection-suggestion row
layout, then wait. This SHALL happen on every Prefill, including on notes
that already have a headword and part of speech; a stored value is shown as
the used row.

The operator SHALL be able to:
- Use another candidate;
- Edit the headword, part of speech and paradigm by hand;
- Continue.

Only Continue (or the configured automatic continue) SHALL start the second
stage. Second-stage lookups SHALL query the agreed headword with the part
of speech as smia's hint.

#### Scenario: Picking the other reading
- **WHEN** Prefill runs on a word note `tanken` and the operator Uses the `tank` row and presses Continue
- **THEN** the headword is `tank`, the PoS is `substantiv`, and the definitions lookup's query is built from `tank`, not `tanken`

#### Scenario: Not continued yet
- **WHEN** the gate is showing and the operator has not continued
- **THEN** no definitions, audio or expressions lookups have been sent (unless configured for stage 1)

### Requirement: Field labels carry no provider badge
The editor SHALL NOT show which provider filled a field beside the field's
label, for any field, nor any stage marker.

#### Scenario: After Prefill
- **WHEN** Prefill has filled the headword, PoS, paradigm and IPA
- **THEN** no field label shows a provider name

### Requirement: Senses are edited inside the Meaning tab
The Meaning section SHALL hold a Senses field of compact numbered rows and,
on word and expression notes, an Unsorted examples tray.
- A closed row SHALL show its first language's pills, the complement if set,
  the other languages as faint letters and a count of its examples.
- An opened row SHALL show every language line as pills and **every**
  example, never collapsed.
- The complement SHALL be an inline editable token, empty meaning none.

No row SHALL show labels, a provider tag or a prefill tag.

#### Scenario: Opening a sense
- **WHEN** a sense with five examples is clicked
- **THEN** all five examples are visible with no "more" control

#### Scenario: Pills, not a joined string
- **WHEN** a sense with `en:["guy","bloke"]` is opened
- **THEN** its en line shows two separate pills `guy` and `bloke` and no `/` character

### Requirement: Definition suggestions are taken, merged and split by the operator
Definition suggestions SHALL stay hidden until the Senses sparkle is pressed.
They SHALL open in the suggestion sheet, which on desktop leaves the senses
visible and droppable.

Taking and merging:
- **Use** SHALL offer Add as new / Merge into each existing sense.
- Dropping a suggested sense on a sense SHALL merge it; dropping it in a gap
  SHALL add it.

Merging SHALL:
- fill missing languages;
- add to a language already present only the pills not equal to one there;
- append examples whose `nb` is not already there;
- keep an existing complement, else take the incoming one;
- offer Undo.

Labels SHALL show on sheet rows only and SHALL NOT be copied. A taken
suggestion SHALL show which sense it went to.

Senses SHALL reorder by drag. A pill SHALL drag to another sense's line, onto
a sense, or into a gap (a new sense). Examples SHALL move between senses and
the tray. On the phone the same actions SHALL be available from action
sheets, without drag.

#### Scenario: Merging a clashing language
- **WHEN** a dict.cc suggestion with `en:["to put"]` is dropped on sense ① whose `en` is `["to place"]`
- **THEN** sense ①'s `en` shows pills `to place` and `to put`, its examples gain the suggestion's examples, the suggestion row shows `Used ①`, and Undo restores ① exactly

#### Scenario: Merging an equal pill
- **WHEN** ordbokene `mann, kar` is merged into sense ① whose `nb` is `["mann"]`
- **THEN** ①'s `nb` shows exactly `mann` and `kar`, with no second `mann`

#### Scenario: Labels are not taken
- **WHEN** a suggestion labelled `i overført betydning` is added as a new sense
- **THEN** the new sense has no labels and the label text appears nowhere in the note

### Requirement: Expressions are a source of new notes, opened from a Related pill
Word and expression notes SHALL show a Related pill in the header. It opens
a drawer (side on desktop, bottom sheet on phone) listing smia's
`/expressions` candidates. Nothing about them SHALL be stored on the note
unless the operator pulls a sense line or example into a sense.

In the list:
- A row whose normalised text equals an existing note's SHALL show ✓ and
  open that note.
- Candidates whose comparison forms match SHALL merge into one row
  (`senses-editor-rehaul` SR10: no leading `å`, no pronoun/object slot
  words, parenthesised groups either removed or unwrapped).
- A Provider | Expression grouping toggle SHALL switch how rows are listed;
  in Expression grouping rows SHALL be sorted by comparison form with the
  headword's words removed.

The create popup:
- SHALL be filled only from the candidate, with no other lookup;
- SHALL default the type to `expression`;
- SHALL always show the PoS picker and every sense unfolded;
- SHALL show audio only when the candidate has `audio: true`;
- SHALL update in place on every edit;
- SHALL accept manual merges from other rows, with Undo.

Create SHALL make a separate draft note and leave the current note unchanged.

#### Scenario: Creating a word note from a particle verb
- **WHEN** the operator presses + on `ta opp`, sets type word and PoS verb, and presses Create
- **THEN** a new draft word note `ta opp` with the candidate's senses exists, the current note is unchanged, and the row shows ✓

#### Scenario: No extra lookups
- **WHEN** the popup is open for a candidate without audio
- **THEN** no ipa, inflections, translations, definitions or tts request has been made

#### Scenario: Default type
- **WHEN** + is pressed on dict.cc `å ta fyr`, which carries `pos: verb`
- **THEN** the popup's type is `expression`

#### Scenario: Spelling variants are one row
- **WHEN** the drawer is open on `falle`
- **THEN** `falle så lang man er`, `å falle så lang en er` and `falle så lang en er` appear as exactly one row

### Requirement: Examples and pills are deleted directly, with multi-step undo
× on an example or a pill (desktop), or Delete in its action sheet (phone),
SHALL delete it at once and show a "Deleted · Undo" toast. An undo/redo pair
beside the Senses label SHALL step back and forth through every senses edit
of the open note, one action per step.

#### Scenario: Delete then undo twice
- **WHEN** the operator deletes example `en hyggelig fyr`, then deletes pill `bloke`, then presses ↶ twice
- **THEN** both the example and the pill are back where they were, and ↷ re-applies the first delete

### Requirement: Suggested examples are taken one at a time
Every Senses-sheet row SHALL show its examples under its pills. Each example
SHALL be takeable alone into a sense or the Unsorted tray (desktop: drag or
Use; phone: Use), and SHALL then show where it went.

#### Scenario: One example of ild
- **WHEN** the operator takes only `har du fyr?` from ordbokene's `ild` row into sense ②
- **THEN** ② gains exactly that example, no pill changes, and the example shows `Used ②` while `sette fyr på` does not

### Requirement: Expression sense lines and examples are pulled into senses as examples
Each sense line of a Related-drawer candidate, and each of its examples, SHALL
be pullable into a sense, a gap between senses, or the Unsorted tray
(desktop: drag or Use; phone: Use). A pull SHALL carry the drawer sense's
**meaning as sense data** — its definition pills per language, and a
complement — and SHALL NOT render any part of a definition into a
parenthesised string. A pulled sense line carries no example.

The destination SHALL decide the shape:

- a **gap** SHALL create a new sense holding the drawer sense's pills per
  language, its complement, and the pulled example if there is one;
- an **existing sense** SHALL union the drawer sense's pills into that sense's
  matching language lines, appending only pills it does not already hold, and
  SHALL append the pulled example if there is one. It SHALL NOT change that
  sense's own complement;
- the **Unsorted tray** SHALL take the pulled example alone, with no sense
  data, and SHALL NOT accept a sense line.

A new sense's complement SHALL be the expression's words that the note's
headword does not account for (ignoring a leading `å`); when that leftover is
non-empty it SHALL be used in place of the drawer sense's own complement, and
when it is empty the drawer sense's complement SHALL be used.

A drawer sense that has already produced a sense on the note SHALL be bound to
it: every later pull from that drawer sense SHALL go into that sense, including
one aimed at a gap, and the pull's destination menu SHALL name that sense
rather than offering a new one. Each pull SHALL show where it went.

#### Scenario: An example carries the meaning with it
- **GIVEN** word note `å samle`, and the drawer's `samle seg` with the sense nb `samles` · `møtes`, en `gather`, and the example `Vi samler oss i gangen.`
- **WHEN** the operator pulls that example into a gap
- **THEN** a new sense holds the pills `samles` and `møtes` on its nb line, `gather` on its en line, the complement `seg`, and that one example

#### Scenario: A Norwegian-only sense line
- **WHEN** a Norwegian-only drawer sense line `sterkt oppglødd` of `i fyr og flamme` is pulled into a gap
- **THEN** a new sense holds the pill `sterkt oppglødd` with the complement from the leftover, and no example containing `(` is created anywhere

#### Scenario: Merging into an existing sense
- **GIVEN** sense ① of `å samle` holds nb `innsamle` · `sanke` with no complement
- **WHEN** the example `Vi samler oss i gangen.` is pulled onto ①
- **THEN** ① holds nb `innsamle` · `sanke` · `samles` · `møtes` as four separate pills, gains an en line `gather`, has that example appended last, and still has no complement

#### Scenario: A second example of the same drawer sense
- **GIVEN** the drawer sense of `samle seg` already made sense ③
- **WHEN** the operator pulls that drawer sense's second example and the destination menu is opened
- **THEN** the menu offers appending to ③ instead of a new sense, and committing appends the example to ③, leaving the number of senses unchanged

#### Scenario: A sense line cannot go to Unsorted
- **WHEN** the operator opens the destination menu for a drawer sense line
- **THEN** Unsorted is not an available destination

#### Scenario: A translated sense line
- **WHEN** dict.cc's `Har du fyr?` line (en `Have you got a light?`, de `Hast du ein Feuerzeug?`) is pulled into a gap
- **THEN** a new sense holds `Have you got a light?` as a pill on its en line and `Hast du ein Feuerzeug?` on its de line, with no example, and nothing is added to Unsorted

#### Scenario: A translated example into Unsorted
- **WHEN** an example `{nb:"Har du fyr?", en:"Have you got a light?"}` is pulled into Unsorted
- **THEN** the tray gains exactly that example and no sense is created or changed

### Requirement: The Senses sheet and the Related drawer take a query
Both SHALL show the shared query field and ↻ in every grouping. In Provider
grouping each provider box SHALL carry ✎ query, which overrides the query for
that provider alone and still applies after switching grouping.

#### Scenario: One provider re-queried in the drawer
- **WHEN** on note `falle` dict.cc's ✎ query is set to `falle for`
- **THEN** dict.cc's box lists `falle for …` expressions while the other providers still answer `falle`

### Requirement: A saved transcription is normalized
When a note is saved with a changed transcription, stabbur SHALL store smia's
`/ipa/normalize` answer for it. When smia cannot answer, stabbur SHALL save
the value as typed, and the save SHALL succeed.

#### Scenario: Pasted IPA with delimiters
- **WHEN** the operator pastes `/ˈkɑːlv/` into Transcription and saves
- **THEN** the field shows `¹kɑːlv` after the save and `GET /api/notes/<id>` returns `transcription: "¹kɑːlv"`

#### Scenario: smia down
- **GIVEN** smia is stopped
- **WHEN** the operator saves a note with transcription `/ˈkɑːlv/`
- **THEN** the save succeeds and the stored value is `/ˈkɑːlv/`

### Requirement: Alternative spellings are edited as blocks under the paradigm
The Word zone SHALL offer optional Alternative spelling blocks below the main
paradigm. Each block SHALL have its own headword, its own suggest action
filling its own paradigm, a remove action, and a Make primary action that
exchanges its headword and paradigm with the main ones. The spellings smia
reported and not yet used SHALL be offered as chips that add a block.

#### Scenario: Pick a smia spelling
- **GIVEN** word note `å lyve`, whose ordbokene answer reported `juge`, `ljuge`, `lyge`
- **WHEN** the operator taps the chip `lyge`
- **THEN** an Alternative spelling block reads `å lyge` with paradigm `lyger`, `løy`, `har løyet`, and the chip `lyge` is gone

#### Scenario: Make primary
- **WHEN** the operator uses Make primary on `å lyge`
- **THEN** Headword reads `å lyge` with its paradigm, the block reads `å lyve` with its paradigm, and IPA and audio are unchanged

### Requirement: Deleting a ready note replaces it
Delete on a `ready` note SHALL open a Replace sheet instead of deleting. The
sheet SHALL list only drafts of the note's type, searchable. Committing SHALL
overwrite the ready note's content with the picked draft's (keeping its id,
display number, type and `ready` status, as the merge replace step does), and
SHALL delete the draft. The commit SHALL be disabled until a draft is picked.
With no same-type draft it SHALL show an empty state and stay disabled.
Deleting a draft SHALL behave as before.

#### Scenario: Replace a ready word
- **GIVEN** ready word `å ta farvel` and word draft `å skylle`
- **WHEN** the operator uses Delete note, picks `å skylle`, and confirms Replace
- **THEN** the note with `å ta farvel`'s id now reads `å skylle` and is ready, and draft `å skylle` no longer exists

### Requirement: Changing a ready note's type moves its content
Picking another type on a `ready` note SHALL open a Move sheet instead of
switching in place. Committing SHALL, in one transaction, create a new
`draft` note of the chosen type holding the ready note's current content
(unsaved edits included), replace the ready note's content from a same-type
draft the operator picked, and delete that draft. The ready note SHALL keep
its id, type and status. The new draft SHALL then open. A `draft` note's
type SHALL still switch in place.

#### Scenario: Ready word to expression
- **GIVEN** ready word `å ta farvel` with sense `sich verabschieden` (complement `(med noen/noe)`) and word draft `å skylle`
- **WHEN** the operator picks type expression, picks `å skylle` and confirms
- **THEN** a new draft expression `å ta farvel` holding that sense is open, the note with the original id reads `å skylle` and is a ready word, and draft `å skylle` no longer exists

### Requirement: The editor never un-readies a stored ready note
When the open note is stored as `ready`, the editor's Draft status control
SHALL be disabled, so the note cannot be set back to draft (D176; operator,
2026-12-15). Picking another type on it SHALL open the Move sheet ("Changing a
ready note's type moves its content") and SHALL never switch the type in
place. A note that is still `draft`, or a new note, keeps both controls
enabled.

#### Scenario: Draft control on a ready note
- **GIVEN** stored ready note `å ta farvel` is open
- **WHEN** the operator looks at the status control
- **THEN** Draft is disabled and Ready is selected

#### Scenario: Draft control on a draft note
- **GIVEN** stored draft note `å skylle` is open
- **WHEN** the operator picks Ready and saves
- **THEN** the note is ready, and on reopening its Draft control is disabled

### Requirement: The inflection gate is re-asked from inside the gate
The gate SHALL offer a re-run control in its footer, between Edit and the
countdown/Continue cluster. Pressing it SHALL re-ask `/inflections` across the
enabled inflections providers — and every kind configured to Stage 1 — with
the note's text **as it reads at press time**, without closing the gate and
without agreeing a headword.

The control SHALL always be enabled while the gate is on its candidate list,
including when the text has not changed, and SHALL be absent while the gate is
in its manual Edit form. While a re-ask is in flight it SHALL show as busy and
SHALL NOT start a second one.

A re-ask SHALL replace only the smia box. The `note` box — the note's stored
headword and part of speech, shown as the Used row — SHALL survive a re-ask
unchanged.

The gate SHALL NOT re-ask by itself, on a text change or otherwise.

#### Scenario: Re-asking after fixing the text
- **GIVEN** the gate is open on word note `samle`, listing smia's candidates for `samle`
- **WHEN** the operator edits the note's text to `samles` and presses the gate's re-run
- **THEN** the smia box lists candidates for `samles`, the gate is still open, and the note's headword and part of speech are unchanged

#### Scenario: The stored reading survives
- **GIVEN** the gate is open on a note whose stored headword is `å samle`, shown in the `note` box as Used
- **WHEN** the operator re-runs after changing the text to `samles`
- **THEN** the `note` box still shows `å samle` marked Used

#### Scenario: No automatic re-ask
- **WHEN** the operator changes the note's text while the gate is open and presses nothing
- **THEN** no `/inflections` request is sent and the listed candidates do not change

#### Scenario: Re-asking an unchanged text
- **GIVEN** the gate is open and the note's text has not been edited
- **WHEN** the operator presses the re-run
- **THEN** the control is enabled, the lookup is sent again, and the list is redrawn

### Requirement: The gate says when its list is older than the note's text
While the gate is showing candidates, it SHALL display the query those
candidates answered. When that query differs from the note's text as it reads
now, the gate SHALL mark it as stale, and SHALL mark the re-run control as
suggested. Both marks SHALL clear once a re-ask has answered.

#### Scenario: The text moves on
- **GIVEN** the gate is open on `samle`
- **WHEN** the operator edits the note's text to `samles`
- **THEN** the smia box shows that it is still answering for `samle`, marked stale, and the re-run control is marked suggested

#### Scenario: Cleared by the re-ask
- **WHEN** the operator then presses the re-run and it answers
- **THEN** the box shows it is answering for `samles` and neither mark is shown

### Requirement: Back to draft moves a ready note's content into a new draft
The editor SHALL offer a `Back to draft` action on a stored `ready` note, in
the note's actions menu and not in the status control. It SHALL open the
Replace picker.

Committing SHALL, in one transaction: create a new `draft` note of the ready
note's type holding the ready note's current content (unsaved edits included),
replace the ready note's content from a same-type draft the operator picked,
and delete that draft. The ready note SHALL keep its id, its type and its
`ready` status. The new draft SHALL then open.

The action SHALL NOT be offered on a note that is stored as `draft`, and SHALL
NOT set any note's status to `draft` other than the newly created one.

#### Scenario: Reworking a ready note
- **GIVEN** ready word note `samle` with headword `å samle`, and word draft `å samle` that is better
- **WHEN** the operator uses Back to draft, picks `å samle`, and confirms
- **THEN** a new word draft holding the old `samle` content is open, the note with the original id now reads `å samle` and is still ready, and the picked draft no longer exists

#### Scenario: The status control is unchanged
- **GIVEN** a stored ready note is open
- **WHEN** the operator looks at the status control
- **THEN** Draft is still disabled, and Back to draft is reachable only from the note's actions menu

#### Scenario: Not offered on a draft
- **GIVEN** a stored draft note is open
- **WHEN** the operator opens the note's actions menu
- **THEN** no Back to draft action is listed

#### Scenario: Nothing to replace it with
- **GIVEN** ready word note `samle` and no other word draft
- **WHEN** the operator uses Back to draft
- **THEN** the picker shows its empty state, the commit stays disabled, and nothing changes

### Requirement: The swap's confirmation states both halves before committing
Before committing a Back to draft, the editor SHALL show a confirmation naming
separately, in plain language: what the ready note's id will hold afterwards
and that it keeps its place, and that the ready note's current content leaves
as a new draft which will open. It SHALL also state that the picked note's own
row is deleted. The commit SHALL be reachable only from that step, and the step
SHALL be able to return to the picker without committing.

#### Scenario: Reviewing the swap
- **WHEN** the operator picks a draft in the Back to draft picker and continues
- **THEN** a step is shown naming the ready slot's new content and its kept place, the new draft and what it carries, and the picked draft's deletion — each as its own statement

#### Scenario: Backing out of the review
- **WHEN** the operator returns from that step to the picker
- **THEN** nothing has changed on either note

### Requirement: A take applies the candidate the gesture was started on
A take SHALL resolve its payload when the gesture begins — the destination
menu opening, or the drag starting — and the commit SHALL apply that resolved
payload. A candidate lookup answering between the gesture's start and its
commit SHALL NOT change what is applied, and SHALL NOT prevent the take.

This SHALL hold for every take: a suggestion sense, a suggestion's own
example, a Related sense line, and a Related example, by menu or by drag.

A candidate's id MAY go stale; it SHALL be used only for the "used" marking,
never to resolve content at commit time.

#### Scenario: A lookup lands while the menu is open
- **GIVEN** the Senses sheet is open and the operator has opened a suggestion's destination menu
- **WHEN** a provider's lookup answers and rebuilds that provider's candidate list, and the operator then picks sense ①
- **THEN** ① gains exactly the suggestion the menu was opened on

#### Scenario: Continuing the gate while a drawer gesture is in flight
- **GIVEN** the operator has opened a Related example's destination menu
- **WHEN** the gate's Continue starts stage 2, which re-asks definitions and expressions, and the operator then picks a sense
- **THEN** that example is added to the picked sense

#### Scenario: The used mark may age, the content may not
- **WHEN** a take's candidate no longer exists in the refreshed list
- **THEN** the take that was already committed is unaffected and the note's content is unchanged by the refresh

### Requirement: An abandoned take says so
No take SHALL fail silently. When a take cannot be applied, the editor SHALL
show a message naming what was abandoned, and SHALL leave the note unchanged
with no dead undo step.

#### Scenario: A destination that no longer exists
- **WHEN** a take's destination sense was removed while the menu was open
- **THEN** a message says the take was not applied, and the note is unchanged

#### Scenario: Never a shrug
- **WHEN** any take is abandoned for any reason
- **THEN** something visible says so — a take that changes nothing and reports nothing is a defect

### Requirement: An empty sense is removed as soon as it is not being edited
A sense SHALL be removed when it holds no pill in any language — a blank or
whitespace-only pill counting as none — **and** has no examples. A complement
or a provider tag SHALL NOT keep such a sense. A sense that has examples SHALL
be kept however empty its definition is.

Removal SHALL be immediate, except for the sense the operator is editing: when
the sense is open and holds the active pill editor or the caret, removal SHALL
be deferred until focus leaves it. Removal SHALL participate in the senses
editor's undo.

#### Scenario: A sense emptied and left
- **GIVEN** sense ② holds one nb pill and no examples
- **WHEN** the operator deletes that pill and then clicks into sense ①
- **THEN** ② is gone and the remaining senses are renumbered

#### Scenario: Retyping a pill
- **GIVEN** sense ② holds the single pill `samles` and no examples
- **WHEN** the operator deletes it and, without leaving the row, types `samles seg`
- **THEN** ② still exists and holds the pill `samles seg`

#### Scenario: A complement is not content
- **GIVEN** sense ② holds no pills, no examples and the complement `seg`
- **WHEN** focus leaves that row
- **THEN** ② is removed

#### Scenario: Examples keep a sense alive
- **GIVEN** sense ② holds no pills and two examples
- **WHEN** focus leaves that row
- **THEN** ② is kept, with both examples

#### Scenario: An unfilled new sense
- **WHEN** the operator presses "+ Add sense" and clicks elsewhere without typing
- **THEN** that sense is removed

#### Scenario: Emptied by a drag
- **WHEN** the operator drags the last pill out of a sense that has no examples, into another sense
- **THEN** the emptied sense is removed, and Undo restores both it and the pill
