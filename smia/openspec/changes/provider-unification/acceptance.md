# Acceptance — provider-unification (smia)

Observed against dev compose, in the smia UI at `/smia/` or with `POST /ipa`. NST must
be imported first: `nb_uttale_tillegg.zip` plus the local `nb_uttale_leksika.zip`.

## IPA, type-wide

- **A1:** `POST /ipa {text:"hus", provider:"wikipron"}`.
  - The response has a `groups` object with exactly the keys `standard, east,
    southwest, west, central, north`, in that order.
  - `standard` is non-empty and the other five are `[]`.
  - The response has no `mode`, `tokens` (top-level), `joined`, `variety` or `best`
    key.
- **A2:** `POST /ipa {text:"se", provider:"nst"}`. Every one of the six groups contains
  `'seː`. No group value lists more than one dialect.
- **A3:** `POST /ipa {text:"tømmer", provider:"nst", pos:"verb"}`.
  - `groups.standard[0]` is `{"ipa":"\"tœmːər", "pos":[…"verb"…,"substantiv"…]}`.
  - `groups.standard[1].ipa` is `'tœmːər`.
  - The same call without `pos` still returns both.
- **A4:** In every response for A1–A3, no `ipa` value contains `/`, `[`, `]` or `.`.
- **A5:** `POST /ipa {text:"å lyse opp", provider:"nst", pos:"verb"}`. The first
  candidates are:
  - `standard` and `east`: `ɔ "lyːsə 'ɔp`
  - `southwest` and `west`: `ɔ "lyːsɑ 'ɔp`
  - `central` and `north`: `ɔ "lyːs 'ɔp`

  Each carries a `tokens` list of three `{text, ipa}` entries.
- **A6:** `POST /ipa {text:"ta på", provider:"nst"}`: `groups.standard[0].ipa` is
  `'tɑː 'poː`. With `text:"ta (på)"`: `'tɑː (pɔ)`. With `text:"se (på noe)"`: an
  `ipa` whose parenthesised part contains no `'` or `"`.
- **A7:** A phrase whose second word is unknown to the provider in some group, e.g.
  `POST /ipa {text:"hus xqzv", provider:"nst"}`. Every group's candidate:
  - contains `…`;
  - carries `partial: true`;
  - is listed after any non-partial candidate.
- **A8:** `POST /ipa {text:"i dag", provider:"kaikki"}` returns kaikki's whole-phrase
  entry, not an assembly. The candidate has no `tokens`.

- **A9:** `POST /ipa {text:"hus", provider:"kaikki"}` (kaikki holds both `/hʉːs/` and
  `[hʉʷːs]`). `groups.standard[0]` has `notation: "phonetic"`, and a `phonemic`
  candidate follows it.

## nst

- **N1:** The `/smia/` provider catalogue shows `nst` with a non-zero record count.
- **N2:** `POST /ipa {text:"lyse", provider:"nst", pos:"verb"}`.
  - `groups.standard[0].ipa` is `"lyːsə`.
  - `'lyːsə` is present, with `pos` containing `adjektiv`.
- **N3:** `POST /ipa {text:"bacheloren", provider:"nst"}`: `groups.standard` is
  non-empty, and so are all five dialect groups.
- **N4:** `POST /ipa {text:"barnet", provider:"nst"}`: `groups.standard` contains both
  `'bɑːɳə` and `'bɑːrnə`, with neither flagged differently.
- **N5:** `POST /ipa {text:"kjøre", provider:"nst"}`:
  - `groups.central[0].ipa` is `"çøːr`;
  - `groups.west[0].ipa` is `"çøːrɑ`;
  - `groups.standard[0].ipa` is `"çøːrə`.
- **N6:** Length. Standard transcriptions for these words:
  - `rett`: `'rɛtː`
  - `kokken`: `"kɔkːən` and `'kɔkːən`, both present
  - `hest`: `'hɛst`, with no `ː`
  - `lyse`: no `ː` after `s`
  - `samarbeid`: no `ː` after `m`
- **N7:** The length agreement test (task 2.4) runs in `pytest` and passes. It prints
  exact ≥ 85% and over-marks ≤ 0.1% against kaikki.
- **N8:** With `nb_uttale_leksika.zip` moved aside, `import_nst`:
  - still imports the standard lexicon (N1 holds);
  - logs a warning naming the missing file;
  - leaves `nst`'s five dialect groups empty instead of failing.
