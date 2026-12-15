# Acceptance criteria

Checked against the rebuilt dev smia (the try-it console at `/smia/`, or a
`POST` to the endpoint) by an agent that did not write the code. Each item
names its design section.

## QF1: articles are never part of a lookup

1. `/definitions {query:"en/ei utfordring", lang:"nb", provider:"dictcc_api"}`
   returns at least one candidate, and its candidates equal those of
   `{query:"utfordring"}`.
2. Same for `{query:"ei/en utfordring"}`. `/inflections
   {query:"ei/en utfordring", provider:"ordbank"}` reports `detected.article`
   `ei/en`, `detected.lemma` `utfordring`, and no `particle`. Its first
   candidate is the noun `utfordring`.
3. `/links {query:"en/ei utfordring", lang:"nb"}`: forvo's `url` is exactly
   `https://forvo.com/word/utfordring/#no`. Filmot's `url` contains
   `/search/utfordring/1` with no `%22` and no `en%2Fei`.
4. `/links {query:"å ta farvel (med noen/noe)", lang:"nb"}`: forvo's `url`
   ends `/word/ta%20farvel/#no`, and filmot's contains `/search/%22ta+farvel%22/1`.
5. For every `/definitions`, `/expressions`, `/tts` and `/ipa` provider in
   `GET /providers`, a query `en/et <noun>` returns the same candidates as
   `<noun>` alone (in possibly different order). The builder names the noun
   used.
6. `/definitions {query:"en"}` and `/links {query:"en"}` are unchanged: `en`
   alone is still looked up as itself.

## QF2: an optional complement in parentheses is a complement

7. `/definitions {query:"ta farvel", lang:"nb", provider:"dictcc_static"}`
   holds an item with `complement` exactly `(med noen/noe)` whose `de`
   includes `verabschieden`, and a different item with `complement`
   `med noen/noe` (`Abschied nehmen`). The same holds for `provider:"dictcc_api"`.
8. `/definitions {query:"forsone seg", provider:"dictcc_static"}` holds an
   item with complement `(med noen/noe)`. `{query:"holde tett"}` holds one
   with complement `(med noe)`.
9. `/expressions {query:"ta", provider:"dictcc_static"}` lists no candidate
   whose expression still reads `å ta farvel (med noen/noe)`.

## QF3: a toneless monosyllable is toneme 1 (D174)

10. `/ipa/normalize {ipa:"/ˈkɑːlv/"}` returns `{ipa:"¹kɑːlv"}`. `{ipa:"kɑːlv"}`
    returns `¹kɑːlv`. `{ipa:"ˈhæɪ"}` returns `¹hæɪ`.
11. `/ipa/normalize {ipa:"aˈbrɔdːənə"}` returns `aˈbrɔdːənə`, `{ipa:"²suːl"}`
    returns `²suːl`, and a two-word input keeps each word's marks as given.
12. `/ipa {query:"kalv", lang:"nb", provider:"kaikki"}` (or any provider whose
    source gives a bare `ˈ` on a monosyllable; the builder names it): no
    one-word, one-syllable candidate's `ipa` starts with `ˈ` or lacks a
    tone mark. Each starts with `¹` or `²`.

## QF4: ordbokene reports spelling variants

13. `/definitions {query:"lyve", lang:"nb", provider:"ordbokene"}`: the verb
    candidate has `variants` exactly `["juge","ljuge","lyge"]`.
14. `{query:"lyge"}`: `variants` exactly `["lyve","juge","ljuge"]`.
    `{query:"skåre"}`: the verb candidate's `variants` contains `score`.
15. `{query:"vedlegge"}`: no candidate carries a `variants` field holding
    `legge ved`. A word with a one-lemma article (`kalv`) has no `variants`
    key.
