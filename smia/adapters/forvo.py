"""
adapters/forvo.py — the `forvo` `/tts` provider (`link-providers` L1).

Forvo was excluded from `/tts` by `tts-afterfixes` TA13 on D-T3's ground
that it "has no accessible API and never will". **That ground is gone**:
the operator holds an API key (`FORVO_TOKEN`, smia/.env), and
`apifree.forvo.com` returns named contributors and downloadable audio.
`forvo` stays a `links` provider as well — the two kinds answer different
questions about it (`adapters/manual_link.py`).

## Why a search, not a word lookup (D2)

Forvo's index is **literal**: `overraske` and `å overraske` are separate
entries, and either may be the one holding a recording. Measured live
2026-12-15:

    overraske    0        å overraske   1   alexanderen18
    vilje        0        med vilje     1   andrewh1112
    hus          1        et hus        1   mabo3  (≠ Angelhead, who read `hus`)

So a single-form `word-pronunciations` call answers "nothing" for words
Forvo plainly has. `words-search` is a SUBSTRING search over the language's
entries and reports `num_pronunciations` per entry, which maps exactly onto
`/tts`'s existing containment rule in one call.

`words-search` returns at most ONE (standard) pronunciation per entry, and
entries have more (`hygge` has four), so every entry that will be offered
gets a `word-pronunciations` call for its full recording list.

## No new vocabulary (D3)

The containment and superset rules are `tts-afterfixes` TA7/TA8, verbatim,
through the shared `norwegian.normalise_phrase` / `contains_headword`
helpers: the headword is the phrase with a leading `å`/`en`/`ei`/`et`
removed, so `et hus` and `hus` are the SAME headword (both exact, both
downloaded), while `et lite hus` is a superset (listed with `audio: true`,
no bytes fetched).

## Country is a filter, never a dialect (D4)

A pronunciation item carries `country` and nothing finer — no city, no
region, and `user-info` is not available on this key tier. A contributor
whose country is not Norway is dropped BEFORE any audio is fetched, and
therefore never reaches the speakers page either (that list is derived from
cached `/tts` candidates). The dialect itself is assigned by the operator
through the existing `speaker_dialect` table, exactly as dict.cc's speakers
are.
"""

from __future__ import annotations

import logging
import os
from urllib.parse import quote

import requests

from audio_cache import store
from cache import ProviderLookupError, UnsupportedPairError
from db.session import session_scope
from norwegian import contains_headword, normalise_phrase, parse_query
from registry import registry

_API_ROOT = "https://apifree.forvo.com"
_HEADERS = {"User-Agent": "Mozilla/5.0"}
_TIMEOUT = 15

# The AUDIO fetch, not the API calls. Forvo's audio hosts are hotlink-
# protected: stabbur hit a live 403 downloading a real Forvo link with
# `requests`' default User-Agent AND with a self-identifying one, and
# documented that a full browser UA plus a `Referer` on forvo.com satisfies
# both checks (`stabbur/routes/enrich.py`). `apifree.forvo.com/audio/...`
# currently answers 200 to a bare `Mozilla/5.0` from here — but "currently,
# from this IP" is not a contract, and the same headers cost nothing.
_AUDIO_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://forvo.com/",
}

# Forvo's own language code for Norwegian is `no` — its language list
# predates the Bokmål/Nynorsk distinction smia uses internally. Same mapping
# the `links` adapter applies.
_LANG_CODES = {"nb": "no"}

# One discovery call per lookup. 100 is Forvo's accepted `pagesize`
# (measured); page 2 is not requested — a query whose substring search
# overflows 100 entries is a query whose tail is noise, and each extra
# entry costs a `word-pronunciations` call against a metered free tier.
_SEARCH_PAGESIZE = 100

# Request budget (left to the builder by the design's Open Questions): the
# exact matches are what the operator asked for and are never capped;
# supersets are listed, not downloaded, but each still costs one
# `word-pronunciations` call, so they are bounded. A broad noun (`hus` ->
# 14 entries, 6 with recordings) sits well inside this.
_MAX_SUPERSET_ENTRIES = 20


def forvo_token() -> str:
    return (os.environ.get("FORVO_TOKEN") or "").strip()


def _get(action_path: str) -> dict:
    token = forvo_token()
    if not token:
        raise ProviderLookupError("forvo needs a FORVO_TOKEN")
    url = f"{_API_ROOT}/key/{quote(token, safe='')}/format/json/{action_path}"
    try:
        resp = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise ProviderLookupError(f"forvo request failed: {exc}") from exc
    if not isinstance(data, dict):
        raise ProviderLookupError("forvo returned an unexpected response shape")
    return data


def _search(term: str, code: str) -> list[dict]:
    """Every entry of `code`'s language whose text contains `term`, with its
    `num_pronunciations`. `original` is the entry as written (`med vilje`);
    `word` is the same with spaces as underscores, which is NOT what a
    transcript should read."""
    data = _get(
        f"action/words-search/search/{quote(term, safe='')}/language/{code}/"
        f"pagesize/{_SEARCH_PAGESIZE}/"
    )
    items = data.get("items")
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def _pronunciations(entry_text: str, code: str) -> list[dict]:
    data = _get(
        f"action/word-pronunciations/word/{quote(entry_text, safe='')}/language/{code}/"
    )
    items = data.get("items")
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def _is_norwegian(item: dict) -> bool:
    """D4 — the ONLY thing `country` is used for. Checked before any audio
    is fetched, so a foreign contributor costs nothing and never reaches the
    speakers list."""
    return (item.get("country") or "").strip().casefold() == "norway"


def _quality_key(item: dict) -> tuple:
    def num(value) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    return (-num(item.get("rate")), -num(item.get("num_positive_votes")), -num(item.get("hits")))


class ForvoTtsAdapter:
    """One `words-search`, then one `word-pronunciations` per offered entry.

    Exact matches are downloaded (`sha256`); supersets are listed
    (`audio: true`). Exact candidates come first, each group ordered by
    Forvo's own quality signals — rating, then positive votes, then hits
    (task 1.7). The cross-provider ordering `/tts` applies on the way out
    (`ordering.order_tts_payload`) is untouched.
    """

    def lookup(self, input_dict: dict) -> dict:
        query, lang = input_dict["query"], input_dict["lang"]
        code = _LANG_CODES.get(lang, lang)
        if lang != "nb":
            # Nothing here is Norwegian-specific except the headword rule,
            # which IS the contract — `normalise_phrase` strips Norwegian
            # articles. Refuse rather than apply it to another language.
            raise UnsupportedPairError(f"forvo does not support language {lang!r}")

        base = parse_query(query).base or query
        wanted = normalise_phrase(base)

        entries = []
        for item in _search(base, code):
            text = (item.get("original") or item.get("word") or "").replace("_", " ").strip()
            if not text:
                continue
            try:
                has_audio = int(item.get("num_pronunciations") or 0) > 0
            except (TypeError, ValueError):
                has_audio = False
            # An entry Forvo reports with no recording is never a candidate
            # — it is what culls `hus`'s 14 search hits to 6.
            if not has_audio:
                continue
            # TA7, unchanged: a transcript CONTAINING the headword is
            # offered; a subset of it never is.
            if not contains_headword(text, wanted):
                continue
            entries.append((text, normalise_phrase(text) == wanted))

        exact = [t for t, is_exact in entries if is_exact]
        all_supersets = [t for t, is_exact in entries if not is_exact]
        supersets = all_supersets[:_MAX_SUPERSET_ENTRIES]
        if len(all_supersets) > len(supersets):
            # Never a silent cap: a truncated tail would read as "Forvo does
            # not have it" rather than "smia stopped asking".
            logging.warning(
                "forvo: %s containing entries for %r, listing the first %d",
                len(all_supersets), base, _MAX_SUPERSET_ENTRIES,
            )

        groups: list[tuple[str, bool, list[dict]]] = []
        for text in exact:
            groups.append((text, True, self._norwegian_recordings(text, code)))
        for text in supersets:
            groups.append((text, False, self._norwegian_recordings(text, code)))

        candidates: list[dict] = []
        seen_ids: set = set()
        with session_scope() as db:
            for text, is_exact, recordings in groups:
                for item in sorted(recordings, key=_quality_key):
                    rec_id = item.get("id")
                    if rec_id is not None:
                        if rec_id in seen_ids:
                            continue
                        seen_ids.add(rec_id)
                    candidate = {
                        "source": "human",  # Forvo publishes no synthesis
                        "voice": item.get("username") or "",
                    }
                    if is_exact:
                        # TA8: only an exact headword match pays for bytes.
                        candidate["sha256"] = self._store_audio(db, item)
                    else:
                        candidate["audio"] = True
                    # TA4: the entry's OWN text, never the query —
                    # `overraske` is answered by a recording of `å overraske`
                    # and the caller must be able to see that.
                    candidate["transcript"] = text
                    candidates.append(candidate)

        return {"candidates": candidates}

    def _norwegian_recordings(self, text: str, code: str) -> list[dict]:
        return [i for i in _pronunciations(text, code) if _is_norwegian(i)]

    def _store_audio(self, db, item: dict) -> str:
        url = item.get("pathmp3")
        if not url:
            raise ProviderLookupError(
                f"forvo recording {item.get('id')} has no pathmp3"
            )
        try:
            resp = requests.get(url, headers=_AUDIO_HEADERS, timeout=_TIMEOUT)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise ProviderLookupError(f"forvo audio request failed: {exc}") from exc
        # A recording that existed but could not be fetched is a FAILURE,
        # not a short answer: `cache.run_lookup` would otherwise store the
        # missing candidate and serve it until a forceRefresh.
        if not resp.content:
            raise ProviderLookupError(f"forvo audio for {item.get('id')} came back empty")
        return store(db, resp.content, resp.headers.get("Content-Type") or "audio/mpeg")


# `available=` is re-checked on every listing and resolution, so an unset
# token leaves `forvo` absent from `GET /providers`' tts list and a `400`
# on `/tts` — a configuration answer, not a request-time failure. Its
# `links` registration is independent and unconditional.
registry.register("tts", "forvo", ForvoTtsAdapter(), available=lambda: bool(forvo_token()))
