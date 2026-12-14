# acceptance — stabbur-ipa-dialects (stabbur)

Observed in dev compose in stabbur's triage and note editor (claude-in-chrome), with
smia's `smia-provider-unification` built and NST imported.

## IPA

- **S1:** On a verb note `tømmer`, open the transcription suggestions with nst.
  - The sheet shows **one box per enabled provider**, with dialect sections inside
    each box (provider-major, S4).
  - Inside nst's box, the `standard` section's first row reads `"tœmːər` and its
    PoS badge shows `verb` (with `subst` in the same badge, since `pos` is a list).
  - The dialect sections inside a box appear in the order standard, east, southwest,
    west, central, north, and dialects nst has no data for are named on one muted
    line rather than shown as empty sections.
  - No section repeats a provider: kaikki's east candidate appears in kaikki's box,
    not in nst's.
- **S2:** In the browser's network panel, the `/api/enrich/ipa` request for S1 carries
  `"pos":"verb"`.
- **S3:** A field holds `'seː`. Using the candidate `'tɑː 'poː` (on note `ta på`)
  leaves the field holding exactly `'tɑː 'poː`, not the two values joined.
- **S4:** The stored transcription `'tɑː 'poː` is displayed as `'tɑː 'poː`, with no
  surrounding `/`.
- **S4a:** No candidate row anywhere in the transcription panel shows the word
  `phonetic` or `phonemic`; on note `tømmer` with nst, the standard section's two
  rows still appear in smia's order with neither labelled.
- **S4b:** Using any candidate row **replaces** the transcription field's whole
  value, and the row it came from then shows as used.
- **S5:** No transcription panel offers a per-word "use this token" action or an
  "assembled from single words" row.
- **S6:** Settings shows a dialect list reading standard, east, southwest, west,
  central, north, every dialect on. After moving `central` to the top and reloading,
  it starts with `central`.
- **S6b:** Switching `standard` off and reloading keeps it off. In the transcription
  sheet no `standard` section appears in any provider box, and `standard` is **not**
  named on any provider's muted "no data" line. Switching it back on restores its
  section in place.
- **S6c:** With `standard` switched off and nst first, prefilling an empty verb note
  `tømmer` writes a non-standard dialect's transcription, not `"tœmːər`.
- **S6d:** With all six dialects switched off, each provider box states that every
  dialect is off, and Prefill leaves the transcription empty (no error, no toast
  claiming a fill).
- **S7:** With `central` first and nst first, prefilling an empty verb note `kjøre`
  writes `"çøːr`. With the default order, it writes `"çøːrə`.
- **S8:** With a preference of `west, standard` and only kaikki enabled for
  transcription, prefilling `hus` writes kaikki's standard candidate (kaikki has no
  west data for `hus`).
- **S8b:** On note `se`, whose transcription is `'seː` in all six dialects, nst's box
  shows **six** sections each holding its own `'seː` row — identical rows are never
  collapsed into one, and no row is labelled with a list of dialects it covers.
- **S9:** A phrase note whose only smia candidates are `partial` (e.g. text `hus xqzv`)
  stays with an empty transcription after Prefill. Its suggestions show the `…`
  candidate with a partial marker.
- **S10:** Seed dev notes with the transcriptions `/¹ʋatnə/`, `[ˈʋâtnə̌]`,
  `/aˈbrɔd.də.nə/` and `'seː`. The dry run lists exactly the first three, with afters
  `'ʋatnə`, `"ʋatnə` and `aˈbrɔddənə`, and the stored values are unchanged. After
  `--apply`, the editor shows those afters, and `'seː`'s `updated_at` is unchanged.
