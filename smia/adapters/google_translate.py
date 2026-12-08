"""
adapters/google_translate.py — `google`, the ONE provider registered for
**two kinds** (`definitions-split` DF8): `/translations` (the engine's
rendering) and `/definitions` (its dictionary surface). Ported from
hover-translate's `TranslatorFactory`/`google/google.ts` (task 6.1): the
same undocumented `translate_a/single` endpoint, same query params.

One module, two adapters, one request shape per kind — each kind makes its
own single call, and `/definitions` adds `dt=bd` + `dt=ss` and sets `hl` to
the SOURCE language. No new host, no new credential, no second request.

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

On `nb→nb` the response carries synsets only (no `dict[]`), so google joins
lexin as a second monolingual opinion. Known-bad data, recorded rather than
hidden: those synsets leak Nynorsk despite `sl=nb` (`eigedom`, `heimstad`)
and degrade on common words (`bil` -> `ause, øse, tut, slede, vogn`). The
operator chose to ship them knowing this — a wrong synonym on a monolingual
lookup is cheap, and the grouping is genuinely useful (`rett` ->
`rettighet` / `matrett`).

`synsets[].entry[].definition_id` is `""` on every row observed, so a
synonym group CANNOT be joined to a `dict[]` translation. That is why
synonyms are candidates of their own pair rather than senses attached to a
translation — and why Norwegian synonyms never appear on `nb→en`/`nb→de`,
where they would be a category error. No kind carries a `synonyms` field.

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

import requests

from cache import ProviderLookupError
from ordering import make_definition_blocks_contiguous
from pos import canonical_pos
from registry import registry

_API_URL = "https://translate.googleapis.com/translate_a/single"


def _get(params) -> dict:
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


def _reverse_sense(reverse_translation) -> list[str]:
    """DF8: `reverse_translation` written as an ordinary sense member with a
    `←` marker, so every provider of this kind uses ONE notation."""
    words = [w for w in (reverse_translation or []) if isinstance(w, str) and w]
    if not words:
        return []
    return [f"[← {' / '.join(dict.fromkeys(words))}]"]


class GoogleDefinitionsAdapter:
    """`/definitions` — Google's own dictionary surface, off the same call."""

    def lookup(self, input_dict: dict) -> dict:
        from_lang, to_lang = input_dict["lang_from"], input_dict["lang_to"]
        data = _get([
            ("client", "gtx"),
            ("q", input_dict["query"]),
            ("sl", from_lang),
            ("tl", to_lang),
            # `hl` is the SOURCE language here: it is what makes the
            # `dict[]`/`synsets` labels come back in Norwegian, i.e. already
            # in smia's canonical vocabulary.
            ("hl", from_lang),
            ("dj", "1"),
            ("dt", "t"),
            ("dt", "bd"),
            ("dt", "ss"),
        ])

        candidates = self._synsets(data) if from_lang == to_lang else self._dictionary(data)
        # DF9: `pos` blocks contiguous. Google already groups by part of
        # speech, but two `dict[]` groups mapping onto one canonical value
        # would otherwise split a block.
        return {"candidates": make_definition_blocks_contiguous(candidates)}

    @staticmethod
    def _dictionary(data: dict) -> list[dict]:
        candidates: list[dict] = []
        for group in data.get("dict", []) or []:
            pos = canonical_pos(group.get("pos"))
            base_form = group.get("base_form") or ""
            entries = [e for e in (group.get("entry") or []) if isinstance(e, dict)]
            # Ordered by `score` descending WITHIN a group where present,
            # otherwise in Google's own order.
            ranked = sorted(
                enumerate(entries), key=lambda item: (-(item[1].get("score") or 0), item[0])
            )
            for _index, item in ranked:
                word = item.get("word")
                if not word:
                    continue
                candidate: dict = {"entry": base_form, "definition": word}
                if pos:
                    candidate["pos"] = pos  # a SCALAR on this kind (DF3)
                senses = _reverse_sense(item.get("reverse_translation"))
                if senses:
                    candidate["senses"] = senses
                candidates.append(candidate)
        return candidates

    @staticmethod
    def _synsets(data: dict) -> list[dict]:
        candidates: list[dict] = []
        for group in data.get("synsets", []) or []:
            pos = canonical_pos(group.get("pos"))
            base_form = group.get("base_form") or ""
            for item in group.get("entry") or []:
                if not isinstance(item, dict):
                    continue
                # Deduplicated WITHIN a group (`["stearinlys",
                # "stearinlys"]` -> `stearinlys`); overlapping groups stay
                # as Google grouped them.
                synonyms = [s for s in (item.get("synonym") or []) if isinstance(s, str) and s]
                definition = " / ".join(dict.fromkeys(synonyms))
                if not definition:
                    continue
                candidate: dict = {"entry": base_form, "definition": definition}
                if pos:
                    candidate["pos"] = pos
                candidates.append(candidate)
        return candidates


registry.register("translations", "google", GoogleTranslateAdapter())
registry.register("definitions", "google", GoogleDefinitionsAdapter())
