# Acceptance — stabbur-small-fixes

Observed in dev compose in a browser (desktop unless stated).

## B1 — Voice on audio candidates

- **B1.1** On a note whose text Pygmalion covers (pick one from smia's
  pygmalion data, e.g. a word the provider returns ≥2 recordings for), opening
  the audio suggestions and selecting the Pygmalion provider shows each
  candidate with its dialect as the grey context line ("Oslo", "Bergen", …),
  so two recordings of the same word are distinguishable on screen.
- **B1.2** A Pygmalion candidate that also carries a context (fuzzy match,
  e.g. "ei avis" for "avis") shows both, e.g. "ei avis · Oslo".
- **B1.3** An audio candidate from a provider that sends no `voice` looks as
  it does today.

## B2 — Merge takes join with " / "

- **B2.1** Survivor text "do", related note text "doen": taking text and
  committing leaves the survivor's text "do / doen".
- **B2.2** Survivor text "Do", related "do": taking text leaves "Do" (no
  duplicate, case ignored).
- **B2.3** Survivor inflection slot `bestemt entall` = "doen", related =
  "doet": after taking inflections the slot reads "doen / doet"; a slot equal
  on both stays single; a slot empty on the survivor and filled on the related
  note reads the related value; a slot filled only on the survivor is kept.
- **B2.4** Taking inflections still sets the survivor's part of speech to the
  related note's; taking part of speech alone leaves inflections unchanged.
- **B2.5** Before committing, the text and inflections take rows preview the
  joined result (e.g. "do / doen").
- **B2.6** The merge sheet's explanatory text states that text and
  inflections are joined, translations and examples are added, and IPA,
  audio, lemma and part of speech replace.
- **B2.7** The same joining applies when merging from the Duplicates page
  group sheet (ready+ready refill flow): the kept note's text after a text
  take reads "kept / taken".
- **B2.8** IPA take still replaces (survivor IPA "a", related "b" → "b").
