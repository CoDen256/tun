"""
adapters/dictcc_api.py — the `dictcc_api` provider: dict.cc's mobile-app
backend (`app_translations.php` / `speak.audio.v2.php`), a different access
path than the public website's obfuscated anti-bot JS that blocked the
original `smia-service-foundation` stub (tasks 5.3/6.5, now un-stubbed —
task 1.6).

One `app_translations.php` call backs three kinds (D-S4's established
"one dataset/adapter, several query paths" pattern, same as kaikki.org):
`translations[]` for `/definitions` (`definitions-split` DF1 moved dict.cc
off `/translations`), `inflections_repl` for
`/inflections`, and for `/tts` the entries' recording list
(`ajax_get_audiorecordings.php`) then one `speak.audio.v2.php` call per
human recording, fetched by its recording id (`lang=rec`) so each candidate
names its speaker in `voice` (tts-candidate-matching).

## lp/dir (task 1.1)

Confirmed live against the real API (not guessed): `lp=DEEN` (DE↔EN),
`lp=ENNO` (EN↔NO), `lp=DENO` (DE↔NO) — `lp=NODE` does not work, `DENO` is
the only valid order for the Norwegian↔German pair. `dir=1` means the
input word (`s` param) is on the *first* language of `lp`; `dir=2` means
it's on the second — confirmed by both directions on all three pairs.

## No inflection tables any more (smia-provider-unification IF1)

dict.cc was dropped from `/inflections`: at most one table per PoS, no
homographs (only "book" for `bok`, never "beech"), no participles, no
phrases, no adverbs, the QUERY reported as the lemma, and annotations
baked into the forms (`liten [m] / lita [f]`). Every table it returned
matched ordbank's, with fewer variants, for a live sequential call per
pair x variant. The `/definitions` and `/tts` adapters are unaffected.

## Why this adapter stays on raw HTTP (`provider-client-policy`)

No published client exists for dict.cc's mobile-app backend at all — it's
a reverse-engineered, undocumented surface (`app_translations.php` /
`speak.audio.v2.php`), not a product dict.cc publishes an SDK for. Nothing
to swap to.
"""

from __future__ import annotations

import html
import re
from typing import NamedTuple

import requests
from sqlalchemy.dialects.postgresql import insert as pg_insert

from audio_cache import exists as blob_exists, store
from cache import ProviderLookupError
from cache import UnsupportedPairError as _UnsupportedPairError
from db.models import DictccRecording
from db.session import session_scope
from adapters._examples import EXPRESSION, finish, join_translations
from adapters._form_expansion import lemma_forms
from example_text import normalise_example_text as normalise_example
from adapters._dictcc_terms import (
    Row,
    build_definition_candidates,
    entry_pos_list,
    parse_term,
)
from norwegian import contains_headword, normalise_phrase, parse_query, query_variants
from registry import registry

_APP_VERSION_CODE = "260804"
_TRANSLATIONS_URL = "https://www.dict.cc/syn/app_translations.php"
_AUDIO_URL = "https://audio.dict.cc/speak.audio.v2.php"
_HEADERS = {"User-Agent": "Mozilla/5.0"}

# {(from, to): (lp, dir)} — dir is which side of `lp` the FROM language is
# on. Only pairs this service actually has data for (D-DC2) — anything
# else is a clear "unsupported pair" error, not a guess.
_PAIRS = {
    ("de", "en"): ("DEEN", 1),
    ("en", "de"): ("DEEN", 2),
    ("en", "nb"): ("ENNO", 1),
    ("nb", "en"): ("ENNO", 2),
    ("de", "nb"): ("DENO", 1),
    ("nb", "de"): ("DENO", 2),
}

# For /tts and /inflections, which take a single `lang`, not a pair: any
# confirmed lp/dir that puts `lang` on one side works as a self-lookup.
# `nb` gets two entries — dict.cc has no monolingual Norwegian dictionary,
# only bilingual pairs, so a word filed only under NO<->EN (not NO<->DE)
# would otherwise never be found (dictcc-norwegian-multi-pair). `en`/`de`
# keep a single pair each — this service only cares about their Norwegian-
# touching side.
_LANG_SELF_LOOKUP_PAIRS: dict[str, list[tuple[str, int]]] = {
    # `dir` is which side of `lp` the LOOKED-UP language is on. Norwegian is
    # the second language of BOTH `DENO` and `ENNO`, so both are dir=2.
    #
    # This read ("ENNO", 1) until 2026-11-16, which asks dict.cc for "stille
    # as an ENGLISH word" and returns 0 entries — so every Norwegian word's
    # EN<->NO-only data (audio AND inflections) was silently unreachable,
    # exactly the gap `dictcc-norwegian-multi-pair` added this list to close.
    # Measured live: `s=stille&lp=ENNO&dir=1` -> 0 entries, `dir=2` -> 14,
    # including the only recordings of "å stille klokka"/"å stille ut".
    "nb": [("DENO", 2), ("ENNO", 2)],
    "en": [("ENNO", 1)],
    "de": [("DEEN", 1)],
}

# dict.cc's own language ids, as they appear in the `_lid<N>_` field of a
# recording key. Confirmed live against "stille": 81 Norwegian, 2 German,
# 1 English.
_LANG_RECORDING_LID = {"nb": "81", "de": "2", "en": "1"}

_RECORDINGS_URL_TEMPLATE = "https://{host}.dict.cc/dict/ajax_get_audiorecordings.php"

# The dict.cc synthetic voice ("Liv" for Norwegian) is NO LONGER REQUESTED.
# The operator's rule: computer-generated audio must never be offered from
# this provider. It is a separate request (`lang=NO&voice=Liv`) and is
# simply not made — elevenlabs and any other dedicated synthesis provider
# are untouched, since those are deliberately configured as synthesisers.
#
# Beware the trap this replaced: `lang=NO_rec_ip` returns audio bytes for
# almost EVERY entry, falling back to synthesis when no human recording
# exists. Probing it therefore cannot tell human from generated — measured
# live, it answered for all 29 "stille" entries including ones with no
# Norwegian recording at all. Availability must be read from
# `ajax_get_audiorecordings.php` instead (see `_fetch_recordings`).
_DICTCC_LANG_CODE = {"nb": "NO", "en": "EN", "de": "DE"}

# One class for every provider, defined in cache.py: an unsupported pair
# is a 4xx caller error, not a provider failure (acceptance 23).
UnsupportedPairError = _UnsupportedPairError


def _get_json(params: dict) -> dict:
    try:
        resp = requests.get(
            _TRANSLATIONS_URL, params={**params, "appversioncode": _APP_VERSION_CODE},
            headers=_HEADERS, timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise ProviderLookupError(f"dict.cc request failed: {exc}") from exc


class Recording(NamedTuple):
    rec_id: str
    user: str
    lid: str


# `<recId>_<user>_<country>_lid<N>_v`. The user is matched greedily so a
# name containing `_` stays whole; recId, country and lid never contain one.
_RECORDING_KEY_RE = re.compile(r"^(\d+)_(.+)_([^_]+)_lid(\d+)_v$")


def _parse_recording_key(key: str) -> Recording | None:
    """One recording key -> (recId, user, lid); None for the `0` no-recording
    token or anything not shaped like a key."""
    m = _RECORDING_KEY_RE.match(key.strip())
    if m is None:
        return None
    return Recording(rec_id=m.group(1), user=m.group(2), lid=m.group(4))


def _fetch_recordings(lp: str, entry_ids: list) -> dict:
    """{entry_id: [Recording, ...]} — every real human recording of each
    entry (its id, speaker and language), from dict.cc's own recordings
    endpoint.

    This is the ONLY reliable signal for "does a human recording exist".
    `speak.audio.v2.php?lang=<L>_rec_ip` returns audio bytes for almost
    every entry, falling back to synthesis when no recording exists, so
    probing it answers "can you make a sound" rather than "is there a
    recording" (measured live: it answered for all 29 "stille" entries,
    including ones with no Norwegian recording at all).

    Live-confirmed request/response shape, taken from the phone app:

        GET https://<lp>.dict.cc/dict/ajax_get_audiorecordings.php
            ?id_str=0+<id>+<id>+...&appversioncode=...

    The host is the pair, lowercased (`deno`, `enno`). `id_str` is a
    SPACE-separated list with a leading `0`. The response is one
    space-separated token per requested id, in the same order — the leading
    `0` consumes the first token — and each token is a `|`-separated list of
    recording keys shaped `<recId>_<user>_<country>_lid<N>_v`. An entry with
    no recordings contributes a literal **`0`** token — NOT an empty string
    (verified; see providers/dict/api.md). That distinction is load-bearing:
    `.strip().split(" ")` below would swallow a genuinely empty trailing
    token, and the length check would then raise and fail the whole pair.

    `<N>` is dict.cc's language id: 81 Norwegian, 2 German, 1 English. One
    entry commonly carries recordings on BOTH sides of the pair, which is
    why the lid has to be matched rather than merely counted — "å stille
    opp noe" has a German recording and no Norwegian one, and offering it
    for a Norwegian note is exactly the complaint this closes.
    """
    if not entry_ids:
        return {}
    id_str = " ".join(["0"] + [str(i) for i in entry_ids])
    url = _RECORDINGS_URL_TEMPLATE.format(host=lp.lower())
    try:
        resp = requests.get(
            url, params={"id_str": id_str, "appversioncode": _APP_VERSION_CODE},
            headers=_HEADERS, timeout=10,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise ProviderLookupError(f"dict.cc recordings request failed: {exc}") from exc

    tokens = resp.text.strip().split(" ")
    # Drop the token belonging to the leading `0`. A response that does not
    # line up with the request is not silently zipped short — a truncated
    # alignment would mislabel one entry's recordings as another's.
    if len(tokens) != len(entry_ids) + 1:
        raise ProviderLookupError(
            f"dict.cc recordings response has {len(tokens)} tokens for "
            f"{len(entry_ids) + 1} requested ids — refusing to align them"
        )

    return {
        entry_id: [rec for key in token.split("|") if (rec := _parse_recording_key(key))]
        for entry_id, token in zip(entry_ids, tokens[1:])
    }


class DictccApiDefinitionsAdapter:
    """`/definitions` for dict.cc's app backend (`definitions-split` DF1:
    dict.cc looks a headword up in a dictionary, so it is not a provider of
    the kind that takes free text).

    Still exact-headword-only (DF6, carrying T1 over unchanged) — not
    `/tts`'s containment rule. Entries now merge by `(pos, definition)`
    with their readings stacked in `senses`, so `engelsk` is ONE candidate
    saying `English` and no sense label is written inside a text string.
    """

    def lookup(self, input_dict: dict) -> dict:
        from_lang, to_lang = input_dict["lang_from"], input_dict["lang_to"]
        pair = _PAIRS.get((from_lang, to_lang))
        if pair is None:
            raise UnsupportedPairError(f"dictcc_api does not support the ({from_lang}, {to_lang}) pair")
        lp, dir_ = pair

        query = input_dict["query"]
        # Query preparation (norwegian-input) only applies when Norwegian is
        # the *source* side — no English/German article-stripping rule is
        # established, per the translate-api spec.
        variants = query_variants(query) if from_lang == "nb" else [query]
        query_base = parse_query(query).base if from_lang == "nb" else query

        text_field = "term2" if dir_ == 1 else "term1"
        source_field = "term1" if dir_ == 1 else "term2"

        # T6: a variant that returns the same entry twice adds nothing —
        # entries are deduplicated by dict.cc's own id before grouping.
        rows: list[Row] = []
        seen_ids: set = set()
        for variant in variants:
            data = _get_json({"s": variant, "dir": dir_, "lp": lp})
            for entry in data.get("translations", []):
                entry_id = entry.get("id")
                if entry_id is not None:
                    if entry_id in seen_ids:
                        continue
                    seen_ids.add(entry_id)
                rows.append(Row(
                    source=entry.get(source_field) or "",
                    target=entry.get(text_field) or "",
                    entry_type=entry.get("entry_type") or "",
                    usage=entry.get("vt_usage") or 0,
                    sort_num=entry.get("sort_num") or 0,
                    order=len(rows),
                ))

        return {"candidates": build_definition_candidates(rows, query_base)}


def _render_senses(by_gender: dict, gender_order: list) -> list[str]:
    """TA5: one member per distinct gender, `[sense / sense / …] {article}`.

    Entries sharing a gender merge — their sense labels join with ` / `
    inside one bracket. The gender mark is ALREADY the article vocabulary
    (`parse_term` maps `{m}`->`en` at the source, D2b), so no payload ever
    spells it `m`/`f`/`n`. Register labels never reach here: `parse_term`
    keeps them separate from senses, and they describe how a word is used,
    not which sense it is.

    A group with neither a sense nor a gender contributes nothing, and the
    caller omits `senses` entirely when the list is empty — never `[]`
    (candidate-contract)."""
    members: list[str] = []
    for key in gender_order:
        labels = by_gender.get(key) or []
        bracket = f"[{' / '.join(labels)}]" if labels else ""
        brace = f"{{{key}}}" if key else ""
        member = " ".join(part for part in (bracket, brace) if part)
        if member and member not in members:
            members.append(member)
    return members


class DictccApiTtsAdapter:
    """`/tts` for dict.cc, rebuilt on DT1-DT5.

    The old adapter fetched EVERY recording of every entry the word
    appears in: `rett` downloaded 20 clips, of which exactly one is the
    word (`rett og slett`, `å ha rett`, `Kunden har alltid rett.`,
    `rett vinkel`, … were the rest). DT1 filters on the exact headword
    BEFORE any audio is fetched, which is the whole of the slowness the
    operator reported.

    Identity is dict.cc's recording id, never the content hash: dict.cc
    serves two differently-encoded copies of one take (rec `1364238`:
    11904 bytes every time, hashes alternating), so a content hash makes
    one recording look like two. The `rec_id -> sha256` memo
    (`dictcc_recording`) keeps one take on one hash across cache
    expiries.

    One candidate per recording, carrying every entry it reads for: a
    recording is of a SOUND, not of a sense, so `rett`'s single clip is
    filed under `substantiv`, `adverb` AND `adjektiv` and matches any of
    those hints — which is the `rett` adjective/adverb bug.
    """

    def lookup(self, input_dict: dict) -> dict:
        query, lang = input_dict["query"], input_dict["lang"]
        pairs = _LANG_SELF_LOOKUP_PAIRS.get(lang)
        if pairs is None:
            raise UnsupportedPairError(f"dictcc_api does not support language {lang!r}")
        dictcc_lang = _DICTCC_LANG_CODE[lang]

        # X1: the base form, with the same parsing /inflections uses —
        # parentheses ignored, a leading `å`/`en`/`ei`/`et` removed, a
        # trailing particle kept. An inflected form is NEVER resolved to
        # its lemma: `husene` finds no recording rather than playing `hus`.
        base = parse_query(query).base if lang == "nb" else query
        wanted = normalise_phrase(base)
        variants = query_variants(base) if lang == "nb" else [base]
        triples = [(lp, dir_, variant) for lp, dir_ in pairs for variant in variants]
        wanted_lid = _LANG_RECORDING_LID.get(lang)

        # DT4: grouped by recording id, each group remembering every entry
        # that reads for it.
        groups: dict[str, dict] = {}
        order: list[str] = []
        seen_entries: set[tuple[str, object]] = set()
        errors: list[ProviderLookupError] = []

        for lp, dir_, variant in triples:
            # Which `term` field holds the queried language's own phrase is
            # fixed by the pair's ORDER, not by `dir`.
            source_field = "term1" if lp[:2] == dictcc_lang else "term2"
            try:
                data = _get_json({"s": variant, "dir": dir_, "lp": lp})
            except ProviderLookupError as exc:
                errors.append(exc)
                continue

            kept = []
            for entry in data.get("translations", []):
                entry_id = entry.get("id")
                entry_key = (lp, entry_id)
                if entry_id is None or entry_key in seen_entries:
                    continue
                seen_entries.add(entry_key)
                term = parse_term(entry.get(source_field) or "")
                # TA7, replacing DT1: containment, decided BEFORE any audio
                # fetch. A transcript CONTAINING the query's headword
                # survives; a subset of it never does. The exact ones get
                # their audio; the rest are listed without it (TA8).
                if not contains_headword(term.phrase, wanted):
                    continue
                kept.append((entry, term))

            if not kept:
                continue

            try:
                recs_by_entry = _fetch_recordings(lp, [e["id"] for e, _t in kept])
            except ProviderLookupError as exc:
                errors.append(exc)
                continue

            for entry, term in kept:
                recordings = [
                    r for r in recs_by_entry.get(entry["id"], ()) if r.lid == wanted_lid
                ]
                for rec in recordings:
                    group = groups.get(rec.rec_id)
                    if group is None:
                        group = groups[rec.rec_id] = {
                            "rec": rec, "lp": lp, "pos": [],
                            # TA5: sense labels grouped by their mapped
                            # article, PER CANDIDATE — over the entries THIS
                            # recording is attached to, never over every
                            # entry of the word.
                            "by_gender": {}, "gender_order": [],
                            "transcript": None, "usage": 0,
                            "order": len(order),
                        }
                        order.append(rec.rec_id)
                    usage = entry.get("vt_usage") or 0
                    group["usage"] = max(group["usage"], usage)
                    if group["transcript"] is None:
                        # TA4 — the phrase READ ALOUD, in dict.cc's own form
                        # (infinitive marker included, `å stille`), with only
                        # its {…}/[…] annotation groups removed: those are
                        # notation, not sound.
                        group["transcript"] = term.phrase
                    for value in entry_pos_list(entry.get("entry_type")):
                        group["pos"].append((-usage, value))
                    key = term.gender  # already the article vocabulary (D2b)
                    if key not in group["by_gender"]:
                        group["by_gender"][key] = []
                        group["gender_order"].append(key)
                    for sense in term.senses:
                        if sense not in group["by_gender"][key]:
                            group["by_gender"][key].append(sense)

        if errors and len(errors) == len(triples):
            raise errors[0]

        candidates: list[dict] = []
        fetch_failures: list[ProviderLookupError] = []
        exact_count = 0
        with session_scope() as db:
            for rec_id in order:
                group = groups[rec_id]
                transcript = group["transcript"] or ""
                # TA8: only an EXACT headword match pays for its audio. A
                # superset is listed with `audio: true` and no `sha256`, so
                # the containment rule (TA7) does not undo the slowness fix
                # DT1 was written for — `rett` downloaded 20 clips.
                is_exact = normalise_phrase(transcript) == wanted
                candidate = {
                    "source": "human",      # X4: every /tts candidate carries it
                    "voice": group["rec"].user,
                }
                if is_exact:
                    try:
                        sha256 = self._recording_sha(db, group["rec"], group["lp"])
                    except ProviderLookupError as exc:
                        fetch_failures.append(exc)
                        continue
                    if sha256 is None:
                        fetch_failures.append(ProviderLookupError(
                            f"dict.cc audio for recording {rec_id} came back as a text error"
                        ))
                        continue
                    candidate["sha256"] = sha256
                    exact_count += 1
                else:
                    candidate["audio"] = True
                # TA4: always present, even when it equals the query.
                candidate["transcript"] = transcript
                pos_values = [v for _u, v in sorted(group["pos"], key=lambda item: item[0])]
                pos_values = list(dict.fromkeys(pos_values))
                if pos_values:
                    candidate["pos"] = pos_values
                # TA5/TA6: no `gender` field — it is derivable from the
                # `{article}` marks below, so a separate one would repeat it.
                senses = _render_senses(group["by_gender"], group["gender_order"])
                if senses:
                    candidate["senses"] = senses
                candidates.append((group["usage"], group["order"], candidate))

        # A recording that existed but could not be fetched is a FAILURE,
        # not a result — `cache.run_lookup` would store the short answer and
        # serve it forever, and only `forceRefresh` would ever escape it.
        # Any failed fetch raises, not merely all of them: since TA7 several
        # exact matches per query is now normal (`stille` -> `stille` AND
        # `å stille`), so "all failed" would let one flaky clip be cached
        # away silently. A loud error the caller can retry beats a cache
        # that is quietly missing a candidate.
        if fetch_failures:
            raise fetch_failures[0]

        # DT5: hint ordering happens after the cache read (ordering.py);
        # here it is the highest contributing usage, then dict.cc's order.
        candidates.sort(key=lambda item: (-item[0], item[1]))
        return {"candidates": [c for _u, _o, c in candidates]}

    def _recording_sha(self, db, rec: Recording, lp: str) -> str | None:
        """DT3 — the recording id is the identity. A recording already
        stored keeps its first hash, even though dict.cc would serve a
        second encoding of the same take.

        The memo is only good while the BYTES are good: `tts_audio` is a
        disposable cache, so `dictcc_recording` can outlive the blob it
        points at. Handing out that `sha256` would give the caller a hash
        whose bytes `GET /tts/{sha256}` cannot serve, so the blob is
        checked and the recording re-fetched when it is gone — and the
        memo is re-pointed at the new bytes, since dict.cc may serve the
        other encoding of the take."""
        memo = db.get(DictccRecording, rec.rec_id)
        if memo is not None and blob_exists(db, memo.sha256):
            return memo.sha256
        audio = self._fetch_audio({"id": rec.rec_id, "lang": "rec", "lp": lp})
        if audio is None:
            return None
        sha256 = store(db, audio, "audio/mpeg")
        if memo is not None:
            memo.sha256 = sha256
            db.commit()
            return sha256
        db.execute(
            pg_insert(DictccRecording.__table__)
            .values(rec_id=rec.rec_id, sha256=sha256)
            .on_conflict_do_nothing(index_elements=[DictccRecording.__table__.c.rec_id])
        )
        db.commit()
        # Re-read so the loser of a race returns the winner's hash.
        row = db.get(DictccRecording, rec.rec_id)
        return row.sha256 if row is not None else sha256

    def _fetch_audio(self, params: dict) -> bytes | None:
        try:
            resp = requests.get(
                _AUDIO_URL,
                params={**params, "error_as_text": "1", "type": "mp3", "appversioncode": _APP_VERSION_CODE},
                headers=_HEADERS, timeout=10,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise ProviderLookupError(f"dict.cc audio request failed: {exc}") from exc
        # error_as_text=1 makes dict.cc return a plain-text error instead of
        # a failed download — a short non-audio response, not an HTTP error.
        if resp.headers.get("Content-Type", "").startswith("text/"):
            return None
        return resp.content


class DictccApiExamplesAdapter:
    """A sixth `/examples` provider (design DC1-DC8, the operator's own
    addition): dict.cc's MULTI-WORD entries for the queried word, as
    `expression` candidates.

    Same `app_translations.php` call as the translations/tts adapters —
    one dataset, several query paths (D-S4). `sort_num` is word count × 10
    plus a section code, which is exactly how the website groups
    "N Words: verbs/nouns/others", so `sort_num >= 20` is "two or more
    words" and the 1-word entries (the headword itself) are dropped.

    dict.cc does not resolve inflection at all (`stilte` → 0 entries), so
    the query is resolved to its lemma(s) through Ordbank first.

    `audio: true` marks a human Norwegian recording reachable through
    `/tts` — read from ONE batched recordings call per pair. **No audio is
    downloaded here**: the recordings are fetched only when a note is
    created, with `POST /tts {query: <the expression as dict.cc wrote it>,
    provider: "dictcc_api"}`.
    """

    def lookup(self, input_dict: dict) -> dict:
        lang = input_dict.get("lang", "nb")
        if lang != "nb":
            return {"candidates": []}
        limit = input_dict.get("limit", 3)
        base = parse_query(input_dict["query"]).base or input_dict["query"]

        with session_scope() as db:
            lemmas = lemma_forms(db, base)

        groups: dict[str, dict] = {}
        order: list[str] = []
        errors: list[ProviderLookupError] = []
        pairs = _LANG_SELF_LOOKUP_PAIRS["nb"]
        # DENO before ENNO (DC7) — `_LANG_SELF_LOOKUP_PAIRS` already lists
        # them in that order.
        for lp, dir_ in pairs:
            target_field = "term1"
            source_field = "term2"
            entries_by_id: dict[object, tuple] = {}
            for lemma in lemmas:
                try:
                    data = _get_json({"s": lemma, "dir": dir_, "lp": lp})
                except ProviderLookupError as exc:
                    errors.append(exc)
                    continue
                for entry in data.get("translations", []):
                    entry_id = entry.get("id")
                    if entry_id is None or entry_id in entries_by_id:
                        continue
                    if (entry.get("sort_num") or 0) < 20:
                        continue  # DC1: the 1-word headword entries
                    term = parse_term(entry.get(source_field) or "")
                    if not term.phrase:
                        continue
                    entries_by_id[entry_id] = (entry, term)

            if not entries_by_id:
                continue

            try:
                recordings = _fetch_recordings(lp, list(entries_by_id))
            except ProviderLookupError:
                # The audio FLAG is a nicety; losing it must not lose the
                # expressions themselves.
                recordings = {}

            language = "de" if lp == "DENO" else "en"
            for entry_id, (entry, term) in entries_by_id.items():
                phrase = normalise_example(term.phrase)
                group = groups.get(phrase)
                if group is None:
                    group = groups[phrase] = {
                        "pos": entry_pos_list(entry.get("entry_type"))[:1],
                        "senses": [], "translations": {"en": [], "de": []},
                        "audio": False, "words": len(phrase.split()),
                        "order": len(order),
                    }
                    order.append(phrase)
                target = parse_term(entry.get(target_field) or "")
                if target.phrase:
                    group["translations"][language].append(target.phrase)
                for sense in term.senses:
                    if sense not in group["senses"]:
                        group["senses"].append(sense)
                if not group["pos"]:
                    group["pos"] = entry_pos_list(entry.get("entry_type"))[:1]
                if any(r.lid == _LANG_RECORDING_LID["nb"] for r in recordings.get(entry_id, ())):
                    group["audio"] = True

        if errors and len(errors) == len(pairs) * max(1, len(lemmas)):
            raise errors[0]

        candidates = []
        for phrase in order:
            group = groups[phrase]
            candidate: dict = {"example": phrase, "type": EXPRESSION}
            if group["pos"]:
                candidate["pos"] = group["pos"]
            if group["senses"]:
                candidate["sense"] = "; ".join(group["senses"])
            translations = {}
            for language in ("en", "de"):
                joined = join_translations(group["translations"][language])
                if joined:
                    translations[language] = joined
            if translations:
                candidate["translations"] = translations
            if group["audio"]:
                candidate["audio"] = True
            candidates.append((group["words"], group["order"], candidate))

        # DC7: fewer words first, then dict.cc's own order. The `pos` hint
        # is applied afterwards, outside the cached payload.
        candidates.sort(key=lambda item: (item[0], item[1]))
        return finish([c for _w, _o, c in candidates], limit)


registry.register("examples", "dictcc_api", DictccApiExamplesAdapter())


registry.register("definitions", "dictcc_api", DictccApiDefinitionsAdapter())
registry.register("tts", "dictcc_api", DictccApiTtsAdapter())
