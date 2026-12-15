# Acceptance: projector-senses-model

Setup: dev compose with stabbur, smia and the mjolnir services running. stabbur
holds ready, audio-carrying notes equal to `mockups/notes.js` (`å lyve`,
`en tank`, `stor`, `å ta farvel`, `fort`, `på`, `en skåre`, `ta noe med en
klype salt`, a listening note and a pronunciation note). One dev publish has
been run. "Open X" means: on hub's `/mjolnir/cards`, click X's card row to open
the preview popup (375 × 812, dark).

The reference rendering of every card below is
`mockups/card-projections.html`, the AFTER rows, comp C2.

## The run itself

- **PS-01** The dev publish completes without error, and its run log shows
  `senses: <k> of <n> eligible notes carry senses` with no `examples:` line.
- **PS-02** `å ta farvel` (`inflections: {}`) is minted. Its card appears on
  `/mjolnir/cards`, where before this change the projector threw on it.

## N face (word)

- **PS-03** Open `å lyve`:
  - The first N line is `[ ²lyːvə ]`, with the `2` drawn as a small raised
    digit (the old superscript look), not an inline `²` character.
  - Then `å lyve`, `lyver`, `løy` and `har løyet` follow, each on its own
    line.
  - No `[2. for noen]` and no participle appear on N.
- **PS-04** Open `fort`. N shows `fort`, then a second line `fortere fortest`.
- **PS-05** Open `en tank`. N's lines are the transcription, then `en tank`,
  `tanken`, `tanker` and `tankene`. The headword is not doubled to
  `en en tank`.

## E face (word, expression)

- **PS-06** Open `å lyve`. E shows 3 lines, numbered `1.`, `2.` and `3.`.
  - Line 2 reads `2. (for noen) lie to someone`, with `(for noen)` gray and
    italic and the definition in the normal style.
  - Line 1 mixes English and German values on one line, joined by ` / `.
- **PS-07** Open `stor`, which has one sense. E reads
  `1. big / large / great / groß`: numbered even though there is only one
  sense.
- **PS-08** Open `å ta farvel`. E reads `1. (med noen/noe) sich verabschieden`
  with the complement gray italic. N shows only `å ta farvel`.
- **PS-09** Open the expression `ta noe med en klype salt`. E shows `1. …` and
  `2. …`, then a third, unnumbered line,
  `take something with a pinch of salt`.

## X face

- **PS-10** Open `en tank`:
  - X shows a paragraph starting `1. Tanken er full av vann.`, then a second
    paragraph starting `2. `.
  - No English example translation and no
    `Han kjøpte en ny tank til akvariet.` (its unsorted example) appear
    anywhere on the card.
- **PS-11** Open `å lyve`. After the example paragraphs, X shows:
  - two participle rows, a gray label (`pres. part.`, `perf. part.`) then
    the form, laid out as columns
  - then three rows of alternative spellings in columns: `å lyge`, `å ljuge`
    and `å juge`, each followed by its own presens, preteritum and perfektum
- **PS-12** Open `en skåre`. X ends with one variant row:
  `en score  scoren  scorer  scorene`.
- **PS-13** Open `på`. E shows 6 numbered lines and X shows 6 numbered
  paragraphs. Each X paragraph's number matches the E line it illustrates.
- **PS-14** For every card in this change, the popup's Tools → Edit HTML shows
  no `<table`.

## Other types

- **PS-15** Open the listening note `Det regner i dag.` Its N second line shows
  `[ deː ²ræɪnər iː ¹dɑːɡ ]` with both tones as small raised digits, in the
  same large Arial look as before.
- **PS-16** Open the pronunciation note `kjøkken`. E shows `[ ²çœkːən ]` with
  the raised `2`, and N is unchanged (`Read out:` / `kjøkken`).

## Regeneration

- **PS-17** Take a word card minted BEFORE this change (old-format content in
  the dev database). After the next publish:
  - its card id and deck are unchanged
  - opening it shows the new numbered E
