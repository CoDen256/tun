"""
adapters/google_translate.py — the `google` /translations provider, ported
from hover-translate's `TranslatorFactory`/`google/google.ts` (task 6.1):
the same undocumented `translate_a/single` endpoint, same query params.

## Response shape -> candidates (MT1-MT4)

**One candidate, holding the engine's rendering**: `sentences[].trans`
concatenated, with `context` = `"Google Translate"` (MT3) and no `pos`, no
`gender` and no `sense` (MT1).

The response's `dict[]` structure — translations grouped by the TARGET
word's part of speech, with `terms` per group — is deliberately NOT read.
Two reasons, both settled by design: its `pos` label (`noun`,
`adjective`) describes the English/German word, not the queried Norwegian
one, so it is not this candidate's part of speech (MT1, D2); and the three
machine-translation providers are walked as one rule, each returning a
single rendering of the query with nothing per provider to unify
(MT1-MT4).

*(Until 2026-12-06 this adapter flattened every `terms` entry of every
`dict[]` group into one slash-joined string, so `stille` nb->en answered
`text: "quiet/still/silent/set/ask/calm/..."`. stabbur stores
`candidates[0].text` verbatim, which made that a dozen unrelated senses
stored as one translation — and reintroduced exactly the slash-parsing
this package removed from `ui.js`. The dictionary is not a rendering.)*

## Why this adapter stays on raw HTTP (`provider-client-policy`, D-L3)

Not "no library exists" — one does: the `translators` package (also used
by `bing_translate.py`) supports Google too. The swap was explored and
declined, not defaulted to: `translators.translate_text(..., translator=
"google")` returns one plain string per call, discarding the `dict[]`
part-of-speech/sense structure parsed above — `translate-multi-candidate`
depends on that structure. Google Cloud Translate's official SDK doesn't
apply either: it's a different, paid, documented product that doesn't
talk to this endpoint (`translate_a/single`) at all.

*(That first reason expired on 2026-12-06: MT1 reads only
`sentences[].trans`, so there is no `dict[]` fidelity left to lose to a
library. The adapter stays on raw HTTP anyway — it works, it is covered by
the mocked fixtures below, and `translators`' Google engine would buy
nothing — but the live-confirmed `dict[]` shape is no longer the argument.
The second reason, the SDK being a different product, stands.)*

Live-tested against this environment hit Google's anti-automation block
from a plain `requests` call (HTTP 429 "Sorry...") regardless of
User-Agent — almost certainly an IP-reputation block on this sandbox's
egress, not a logic bug; a real browser's `fetch()` from the same sandbox
(different trust context/cookies) got a normal 200, which is how the
`dict[]` structure above was confirmed live rather than guessed. The
request shape and response parsing match hover-translate's working
production code, and are covered by tests/test_translate_adapters.py's
mocked response fixtures.
"""

from __future__ import annotations

import requests

from cache import ProviderLookupError
from registry import registry

_API_URL = "https://translate.googleapis.com/translate_a/single"
_ENGINE_NAME = "Google Translate"


class GoogleTranslateAdapter:
    def lookup(self, input_dict: dict) -> dict:
        text = input_dict["query"]
        from_lang = input_dict["lang_from"]
        to_lang = input_dict["lang_to"]

        params = [
            ("client", "gtx"),
            ("q", text),
            ("sl", from_lang),
            ("tl", to_lang),
            ("hl", to_lang),
            ("dj", "1"),
            ("dt", "t"),
            ("dt", "bd"),
            ("dt", "rm"),
            ("dt", "rw"),
        ]

        try:
            resp = requests.get(_API_URL, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderLookupError(f"google translate request failed: {exc}") from exc

        # MT1 — ONE candidate whose `text` is the ENGINE'S RENDERING, with
        # no `pos`, no `gender`, no `sense`. `sentences[].trans` is that
        # rendering; `dict[]` is Google's dictionary of the target word and
        # is deliberately not read (see the module docstring). MT3:
        # `context` is the engine's own name, so a machine rendering is
        # never mistaken for a dictionary sense in the sheet.
        translated_text = "".join(
            sentence.get("trans", "") for sentence in data.get("sentences", []) or []
        )

        return {"candidates": [{"text": translated_text, "context": _ENGINE_NAME}]}


registry.register("translations", "google", GoogleTranslateAdapter())
