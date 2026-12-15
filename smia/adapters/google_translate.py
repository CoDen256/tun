"""
adapters/google_translate.py — `google`, the ONE provider registered for
**two kinds** (`definitions-split` DF8): `/translations` (the engine's
rendering) and `/definitions` (its dictionary surface). Ported from
hover-translate's `TranslatorFactory`/`google/google.ts` (task 6.1): the
same undocumented `translate_a/single` endpoint, same query params.

One module, two adapters. `/translations` makes one call; `/definitions`
makes two (`en` and `de`, `senses-and-expressions` SE16), each adding
`dt=bd` + `dt=ss` and setting `hl` to the SOURCE language. No new host, no
new credential.

## `/translations` (MT1, DF10)

**One candidate, holding the engine's rendering**: `sentences[].trans`
concatenated, `{text}` and nothing else. The `context` naming the engine is
gone — the required top-level `provider` already says it, and the reason a
caller needed it (telling a rendering from a dictionary sense) is now
carried by the endpoint itself.

## `/definitions` (DF8) — and a correction

**`dict[]`'s `pos` describes the SOURCE word, not the target one.** This
adapter's docstring asserted the opposite until 2026-12-08, and
`provider-contract-unify` MT1/D2 ignored `dict[]` on that basis. It is
withdrawn as factually wrong, measured live
(`sl=nb&tl=en&hl=nb&dt=t&dt=bd&dt=ss`, HTTP 200 from this sandbox):

    lys -> dict [ {pos:"adjektiv", base_form:"lys", entry:[
                    {word:"light", reverse_translation:["lys","lett"], score:0.56},
                    {word:"bright", reverse_translation:["lys"], score:0.05}]},
                  {pos:"substantiv", base_form:"lys", terms:["light","candle"]} ]
           synsets [ {pos:"substantiv", base_form:"lys",
                      entry:[{synonym:["stearinlys"]}]} ]

`base_form` is Norwegian, the labels are Norwegian (`adjektiv`,
`substantiv`, `adverb` — already smia's canonical vocabulary) and `synsets`
returns Norwegian synonyms.

Coverage is patchy by nature: `fyr` and `å stille opp` return no `dict[]`
at all, so `/definitions` returns ZERO candidates — honest, and a valid
cacheable result rather than an error.

The `synsets` are Norwegian synonyms. Known-bad data, recorded rather than
hidden: they leak Nynorsk despite `sl=nb` (`eigedom`, `heimstad`) and
degrade on common words (`bil` -> `ause, øse, tut, slede, vogn`). The
operator chose to ship them knowing this.

`synsets[].entry[].definition_id` is `""` on every row observed, so a
synonym group CANNOT be joined to a `dict[]` translation. Since
`senses-and-expressions` SE16 a synonym group is an item of its own, keyed
`nb` and labelled `synonym`, inside the same `(base_form, pos)` candidate
as the translations — never merged into one of them. No kind carries a
`synonyms` field.

## Why this adapter stays on raw HTTP (`provider-client-policy`, D-L3)

Not "no library exists" — one does: the `translators` package (also used
by `bing_translate.py`) supports Google too. The swap was explored and
declined: `translators.translate_text(..., translator="google")` returns
one plain string per call, discarding exactly the `dict[]`/`synsets`
structure `/definitions` is built on. Google Cloud Translate's official SDK
doesn't apply either: it's a different, paid, documented product that
doesn't talk to this endpoint (`translate_a/single`) at all.

Live-tested against this environment hit Google's anti-automation block
from a plain `requests` call (HTTP 429 "Sorry...") at times — almost
certainly an IP-reputation block on this sandbox's egress, not a logic bug;
it did not reproduce on 2026-12-08. The request shape and response parsing
match hover-translate's working production code, and are covered by
tests/test_translate_adapters.py's and tests/test_definitions.py's mocked
response fixtures.
"""

from __future__ import annotations

import sys

import requests

from cache import ProviderLookupError
from ordering import make_definition_blocks_contiguous
from pos import canonical_pos
from norwegian import without_article
from registry import registry
from senses import make_item, require_nb

_API_URL = "https://translate.googleapis.com/translate_a/single"


def _get(params) -> dict:
    # One line per outbound request, so "how many calls did that lookup
    # make" is observable in the container log (SE16: exactly two for a
    # cold `/definitions` call). The query text is not logged.
    shown = {k: v for k, v in params if k in ("sl", "tl")}
    print(f"[google] translate_a/single sl={shown.get('sl')} tl={shown.get('tl')}", file=sys.stderr, flush=True)
    try:
        resp = requests.get(_API_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise ProviderLookupError(f"google translate request failed: {exc}") from exc
    if not isinstance(data, dict):
        # `dj=1` asks for the keyed object shape; without it (or when the
        # endpoint falls back) this surface answers with a bare ARRAY, and
        # `data.get(...)` would raise an AttributeError out of the adapter
        # — a 500 where the contract says a provider failure is a 502.
        raise ProviderLookupError(
            f"google translate returned an unexpected shape: {type(data).__name__}"
        )
    return data


class GoogleTranslateAdapter:
    """`/translations` — the engine's rendering, one candidate, one key."""

    def lookup(self, input_dict: dict) -> dict:
        data = _get([
            ("client", "gtx"),
            ("q", input_dict["query"]),
            ("sl", input_dict["lang_from"]),
            ("tl", input_dict["lang_to"]),
            ("hl", input_dict["lang_to"]),
            ("dj", "1"),
            ("dt", "t"),
        ])
        # DF10 — `{text}` and NOTHING else. `dict[]` is the dictionary of
        # the queried word and belongs to `/definitions`; `context` naming
        # the engine is removed.
        text = "".join(
            sentence.get("trans", "") for sentence in data.get("sentences", []) or []
        )
        return {"candidates": [{"text": text}]}


class GoogleDefinitionsAdapter:
    """`/definitions` — Google's own dictionary surface (SE16).

    On `lang: "nb"` exactly TWO requests are made, one per target (`en`,
    `de`), each with `dt=bd` + `dt=ss` and `hl` set to the source language.
    The Norwegian `synsets` come back on both, so no third `nb→nb` call is
    needed (the recorded `lys` nb→en fixture carries `stearinlys`).

    Items are grouped into `(base_form, pos)` candidates (SE2), sections
    ordered `nb`, `en`, `de`:
    - a dictionary word: `{definition: {<target>: word}, labels: ["← …"]}`,
      by `score` descending within its group;
    - a synonym group, deduplicated across both responses:
      `{definition: {nb: [a, b]}, labels: ["synonym"]}` — the label stops a
      synonym from reading like a Norwegian explanation next to
      ordbokene's. google never splits or joins (`sense-synonym-lists` SY3):
      the synonym list it already holds is emitted as-is.

    google has no gender and no examples, so neither is ever set."""

    TARGETS = ("en", "de")

    def lookup(self, input_dict: dict) -> dict:
        require_nb("google", input_dict)
        # QF1: an article is a gender hint, never part of the lookup.
        query = without_article(input_dict["query"])
        responses = {
            target: _get([
                ("client", "gtx"),
                ("q", query),
                ("sl", "nb"),
                ("tl", target),
                # `hl` is the SOURCE language: it is what makes the
                # `dict[]`/`synsets` labels come back in Norwegian, i.e.
                # already in smia's canonical vocabulary.
                ("hl", "nb"),
                ("dj", "1"),
                ("dt", "t"),
                ("dt", "bd"),
                ("dt", "ss"),
            ])
            for target in self.TARGETS
        }

        groups: dict[tuple, dict] = {}

        def group_for(base_form, pos):
            key = (base_form, pos)
            if key not in groups:
                groups[key] = {"nb": [], "en": [], "de": []}
            return groups[key]

        for target, data in responses.items():
            for group in data.get("dict", []) or []:
                pos = canonical_pos(group.get("pos"))
                base_form = group.get("base_form") or ""
                entries = [e for e in (group.get("entry") or []) if isinstance(e, dict)]
                ranked = sorted(
                    enumerate(entries), key=lambda item: (-(item[1].get("score") or 0), item[0])
                )
                section = group_for(base_form, pos)[target]
                for _index, item in ranked:
                    word = item.get("word")
                    if not word:
                        continue
                    reverse = [
                        w for w in (item.get("reverse_translation") or [])
                        if isinstance(w, str) and w
                    ]
                    labels = [f"← {' / '.join(dict.fromkeys(reverse))}"] if reverse else None
                    made = make_item({target: word}, labels=labels)
                    if made is not None and made not in section:
                        section.append(made)
            for group in data.get("synsets", []) or []:
                pos = canonical_pos(group.get("pos"))
                base_form = group.get("base_form") or ""
                section = group_for(base_form, pos)["nb"]
                for item in group.get("entry") or []:
                    if not isinstance(item, dict):
                        continue
                    synonyms = [s for s in (item.get("synonym") or []) if isinstance(s, str) and s]
                    # SY3: google never splits or joins — its synonym group
                    # is emitted as the list it already is.
                    made = make_item({"nb": synonyms}, labels=["synonym"]) if synonyms else None
                    if made is not None and made not in section:
                        section.append(made)

        candidates = []
        for (base_form, pos), sections in groups.items():
            items = sections["nb"] + sections["en"] + sections["de"]
            if not items:
                continue
            candidate: dict = {"entry": base_form}
            if pos:
                candidate["pos"] = pos  # unrecognised label -> no pos
            candidate["definitions"] = items
            candidates.append(candidate)
        # DF9: `pos` blocks contiguous.
        return {"candidates": make_definition_blocks_contiguous(candidates)}


registry.register("translations", "google", GoogleTranslateAdapter())
registry.register("definitions", "google", GoogleDefinitionsAdapter())
