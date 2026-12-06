"""
adapters/dictcc_api.py — the `dictcc_api` provider: dict.cc's mobile-app
backend (`app_translations.php` / `speak.audio.v2.php`), a different access
path than the public website's obfuscated anti-bot JS that blocked the
original `smia-service-foundation` stub (tasks 5.3/6.5, now un-stubbed —
task 1.6).

One `app_translations.php` call backs three kinds (D-S4's established
"one dataset/adapter, several query paths" pattern, same as kaikki.org):
`translations[]` for `/translations`, `inflections_repl` for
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

## Inflection table parsing (task 1.3)

Confirmed shapes, live:
- `NOUN`, Norwegian 4-slot: `indefinite.sg | definite.sg | indefinite.pl |
  definite.pl` (e.g. "kalv"/"hus") — maps onto
  `substantiv {article, sg_indef, sg_def, pl_indef, pl_def}` directly.
- `NOUN`, German 2-slot: `sg | pl` only, no indefinite/definite split
  (e.g. "Haus": "das Haus | die Häuser") — maps onto `sg_indef`/`pl_indef`
  only; `sg_def`/`pl_def` are legitimately absent, not a parsing gap.
- `VERB`, German 3-slot: `infinitive | preterite | pp` (no `presens` slot —
  German doesn't have one fixed present-tense form the way this table
  format expects) and Norwegian 4-slot: `å infinitive | present |
  preterite | pp` — both map onto `verb {infinitiv, presens, preteritum,
  perfektum}` (presens omitted when absent).
- A single query can return *multiple* POS blocks (e.g. "gehen" is both a
  German verb and, as "das Gehen", a noun) — each becomes its own
  candidate, same "never auto-pick" philosophy as every other
  `/inflections` provider.
- `ADJ` (and anything else) is NOT parsed: its declension sub-structure
  (German strong/weak forms split across three sub-blocks, confirmed live
  against "schön") isn't a clean single pipe-delimited label line, and
  doesn't map onto this service's Norwegian-shaped `adjektiv` keys anyway.
  Parsing stops at the first unrecognized POS block — best-effort, not a
  guess.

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

from audio_cache import store
from cache import ProviderLookupError
from db.session import session_scope
from norwegian import display_dictcc_phrase, normalize_dictcc_phrase, query_variants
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

_POS_MAP = {
    "NOUN": "substantiv",
    "VERB": "verb",
    "ADJ": "adjektiv",
}

_NOUN_LABELS = {
    "sg": "sg_indef",
    "pl": "pl_indef",
    "indefinite.sg": "sg_indef",
    "definite.sg": "sg_def",
    "indefinite.pl": "pl_indef",
    "definite.pl": "pl_def",
}
_VERB_LABELS = {
    "infinitive": "infinitiv",
    "present": "presens",
    "preterite": "preteritum",
    "pp": "perfektum",
}
_ADJ_LABELS = {
    "m/f": "positiv",
    "n": "nøytrum",
    "pl/definite": "flertall",
    "comparative": "komparativ",
    "superlative": "superlativ",
}


class UnsupportedPairError(ProviderLookupError):
    pass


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


# The article words dict.cc writes into an article-marked slot, for the
# three languages this adapter covers. Used to find the *leading run* of
# article forms in a slot, which can be several alternatives joined by "/"
# — a two-gender Norwegian noun ("en / et do") writes both genders into
# the article slot, and the old "first whitespace token" read turned the
# singular indefinite of "do" into the string "/ et do"
# (dictcc-parsing-fixes).
_ARTICLE_WORDS = ("en", "et", "ei", "der", "die", "das")
_ARTICLE_RUN_RE = re.compile(
    r"^\s*((?:%s)(?:\s*/\s*(?:%s))*)\s+(\S.*)$" % ("|".join(_ARTICLE_WORDS), "|".join(_ARTICLE_WORDS)),
    re.IGNORECASE,
)


def _split_article(seg: str) -> tuple[str | None, str]:
    """Split an article-marked noun slot into (article, inflected form).

    Every article form the slot carries is lifted, joined with "/" as
    dict.cc joins alternatives: `"en / et do"` -> `("en/et", "do")`,
    `"en kalv"` -> `("en", "kalv")`, `"das Haus"` -> `("das", "Haus")`.
    When no article run can be identified — or nothing would be left for
    the inflected form — returns `(None, seg)` so the caller keeps the
    whole segment and sets no article.
    """
    m = _ARTICLE_RUN_RE.match(seg)
    if not m:
        return None, seg
    article = re.sub(r"\s*/\s*", "/", m.group(1).strip())
    rest = m.group(2).strip()
    if not article or not rest:
        return None, seg
    return article, rest


def _parse_inflection_blocks(inflections: str) -> list[dict]:
    if not inflections:
        return []

    candidates = []
    row_pattern = re.compile(r'<tr[^>]*title="([^"]*)"[^>]*>(.*?)</tr>', re.DOTALL)

    for m_row in row_pattern.finditer(inflections):
        title_attr = html.unescape(m_row.group(1))
        row_content = m_row.group(2)

        pos_m = re.search(r'<b>(NOUN|VERB|ADJ|ADV)</b>', row_content)
        if not pos_m:
            continue
        pos_tag = pos_m.group(1)
        if pos_tag not in _POS_MAP:
            continue

        # The inflection data cell is marked width="95%" — prefer that
        # (live-confirmed: some rows have a trailing empty `<td>` *after*
        # the data cell, e.g. German nouns' `align="right"` cell, so the
        # *last* `<td>` is not reliably the data one). Fall back to the
        # last cell only when no such attribute is present.
        cell_m = re.search(r'<td[^>]*width=["\']95%["\'][^>]*>(.*?)</td>', row_content, re.DOTALL)
        if cell_m:
            cell_html = cell_m.group(1)
        else:
            tds = re.findall(r'<td[^>]*>(.*?)</td>', row_content, re.DOTALL)
            cell_html = tds[-1] if tds else ""

        # Normalize pipe separators into a common delimiter
        normalized_cells = re.sub(r'<span[^>]*class=["\']infl_pipe["\'][^>]*>\s*\|\s*</span>', '|||', cell_html)
        normalized_cells = normalized_cells.replace('|', '|||')

        cell_list = normalized_cells.split('|||')
        segments = []
        for cell in cell_list:
            # Split individual cell content by <br> if a cell spans multiple labels
            sub_parts = re.split(r'<br\s*/?>', cell, flags=re.IGNORECASE)
            for part in sub_parts:
                clean_part = re.sub(r'<[^>]+>', '', part)
                clean_part = html.unescape(clean_part)
                clean_part = re.sub(r'\s+', ' ', clean_part).strip()
                if clean_part:
                    segments.append(clean_part)

        # Extract and expand labels from the title attribute. Each label's
        # own "article" marker is tracked individually (not a single
        # row-wide flag) — the Norwegian 4-slot table only marks the
        # indefinite singular ("article indefinite.sg | definite.sg | ..."),
        # but German's 2-slot table marks *every* slot ("article sg |
        # article pl"), since each German slot's cell literally carries its
        # own article word ("das Haus" | "die Häuser").
        raw_labels = [l.strip() for l in title_attr.split("|")]

        expanded_labels = []
        label_has_article = []
        for l in raw_labels:
            is_article = "article" in l.lower()
            clean_l = l.replace("article", "").strip().lower()
            if not clean_l:
                continue
            if "pl/definitecomparative" in clean_l:
                expanded_labels.extend(["pl/definite", "comparative"])
                label_has_article.extend([is_article, is_article])
            else:
                expanded_labels.append(clean_l.replace("å ", ""))
                label_has_article.append(is_article)

        label_map = {
            "NOUN": _NOUN_LABELS,
            "VERB": _VERB_LABELS,
            "ADJ": _ADJ_LABELS,
        }[pos_tag]

        paradigm = {}
        for label, seg, has_article in zip(expanded_labels, segments, label_has_article):
            key = label_map.get(label)
            if not key or not seg or seg == "-":
                continue

            if pos_tag == "NOUN" and has_article:
                article, rest = _split_article(seg)
                if article is None:
                    # No article run could be identified — the whole
                    # segment stays in the inflected slot and no
                    # `article` is set. A visible gap, never a guessed
                    # split (dictcc-parsing-fixes D1).
                    paradigm[key] = rest
                else:
                    # The first slot's article is the canonical one (it's
                    # what the Norwegian shape's single `article` key
                    # means too); a later slot's own article word (e.g.
                    # German plural "die") is discarded, not stored.
                    if "article" not in paradigm:
                        paradigm["article"] = article
                    paradigm[key] = rest
            elif pos_tag == "VERB" and key == "infinitiv":
                paradigm[key] = re.sub(r'^å\s+', '', seg)
            else:
                paradigm[key] = seg

        candidates.append({"pos": _POS_MAP[pos_tag], "paradigm": paradigm})

    return candidates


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


def _entry_context(
    entry_type: str | None, source: str, query_norm: str, *, verbatim: bool = False
) -> str | None:
    """The bracketed `[type] phrase` context string, built by the one
    helper for `/translations` and `/tts` candidates so one parse rule in
    the caller covers both kinds (dictcc-parsing-fixes D2).

    `source` is the dict.cc field on the *queried* language's side — its
    own notion of which exact phrase was matched.

    `verbatim` is the one place the two kinds differ, and it is deliberate:

    - `/translations` (verbatim=False) keeps the established convention —
      a phrase that differs from the bare query is shown through
      `display_dictcc_phrase`, which strips the `å ` infinitive marker, so
      the context reads `[verb] stille krav`. A direct word match echoes
      the raw field (annotations and all).
    - `/tts` (verbatim=True) must name **what is actually read aloud in
      that recording**. The recording of entry 2226742 says *"å stille
      krav"*, marker included, because `term2` is what was recorded. A
      context that dropped the `å ` would mislabel the audio, so the
      source field is passed through untouched.
    """
    parts = []
    if entry_type:
        parts.append(f"[{entry_type}]")
    if verbatim:
        if source:
            parts.append(source)
    elif normalize_dictcc_phrase(source) != query_norm:
        parts.append(display_dictcc_phrase(source))
    elif source:
        parts.append(source)
    return " ".join(parts) if parts else None


class DictccApiTranslateAdapter:
    def lookup(self, input_dict: dict) -> dict:
        from_lang, to_lang = input_dict["lang_from"], input_dict["lang_to"]
        pair = _PAIRS.get((from_lang, to_lang))
        if pair is None:
            raise UnsupportedPairError(f"dictcc_api does not support the ({from_lang}, {to_lang}) pair")
        lp, dir_ = pair

        # Query preparation (norwegian-input) only applies when Norwegian is
        # the *source* side — no English/German article-stripping rule is
        # established, per the translate-api spec.
        variants = query_variants(input_dict["query"]) if from_lang == "nb" else [input_dict["query"]]

        # Group by (entry_type, source phrase) — translate-multi-candidate
        # D-TM1/D-TM2 — NOT by entry_type alone (the earlier approach):
        # live-confirmed querying "komme" returns 18 entries all tagged
        # "verb", covering a dozen distinct phrasal-verb senses ("å komme",
        # "å komme over", "å komme i vei", ...), which entry_type-only
        # grouping collapsed into one unreadable giant candidate. The
        # source-language field (the side matching the query's language —
        # term2 here, term1 if dir_==1) is dict.cc's own notion of "which
        # exact phrase was matched"; only entries matching the identical
        # source phrase (verbatim string — e.g. three entries all reading
        # "å komme i vei") are true same-sense synonyms and join with "/".
        # Entries sharing just an entry_type but a different source phrase
        # become separate candidates, each carrying that phrase in its
        # context so it's clear which bigger expression it came from.
        text_field = "term2" if dir_ == 1 else "term1"
        source_field = "term1" if dir_ == 1 else "term2"
        query_norm = normalize_dictcc_phrase(input_dict["query"])

        groups: dict[tuple[str | None, str], list[str]] = {}
        order: list[tuple[str | None, str]] = []
        for variant in variants:
            data = _get_json({"s": variant, "dir": dir_, "lp": lp})
            for entry in data.get("translations", []):
                entry_type = entry.get("entry_type") or None
                source = entry[source_field]  # term2
                key = (entry_type, source)
                if key not in groups:
                    groups[key] = []
                    order.append(key)
                groups[key].append(entry[text_field])

        if not order:
            return {"candidates": []}

        candidates = []
        for entry_type, source in order:
            # Different variants can resolve to the exact same entry —
            # dedupe (translate-multi-candidate's own grouping key already
            # collapses that per entry, but within one group's joined text
            # the same translation shouldn't repeat).
            texts = list(dict.fromkeys(groups[(entry_type, source)]))
            candidate = {"text": "/".join(texts)}
            context = _entry_context(entry_type, source, query_norm)
            if context:
                candidate["context"] = context
            candidates.append(candidate)
        return {"candidates": candidates}


class DictccApiInflectAdapter:
    def lookup(self, input_dict: dict) -> dict:
        word, lang = input_dict["query"], input_dict["lang"]
        pairs = _LANG_SELF_LOOKUP_PAIRS.get(lang)
        if pairs is None:
            raise UnsupportedPairError(f"dictcc_api does not support language {lang!r}")

        # Each (pair, variant) combination is an independent dataset — a
        # combination with no table for this word is a normal empty
        # result, not a failure; only every combination erroring out fails
        # the whole lookup (dictcc-norwegian-multi-pair design.md D2,
        # widened by norwegian-input-normalization design D4 to cross the
        # variant list), so one combination's transient hiccup doesn't sink
        # a lookup another combination would have answered.
        # Query preparation only applies to Norwegian input (no English or
        # German article-stripping rule is established) — an `en`/`de`
        # self-lookup applies no variant fan-out.
        variants = query_variants(word) if lang == "nb" else [word]
        triples = [(lp, dir_, variant) for lp, dir_ in pairs for variant in variants]

        candidates: list[dict] = []
        seen: set[tuple] = set()
        errors: list[ProviderLookupError] = []
        for lp, dir_, variant in triples:
            try:
                data = _get_json({"s": variant, "dir": dir_, "lp": lp})
            except ProviderLookupError as exc:
                errors.append(exc)
                continue
            blocks = _parse_inflection_blocks(data.get("inflections"))
            for block in blocks:
                candidate = {"lemma": word, **block}
                # Identity for dedup is (pos, paradigm) — two combinations
                # resolving to the exact same table collapse into one
                # candidate; different paradigms for the same lemma (one
                # combination fills a gap another has) both survive, same
                # as any other inflections provider's "never silently
                # merge" philosophy.
                key = (candidate["pos"], tuple(sorted(candidate["paradigm"].items())))
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(candidate)

        if errors and len(errors) == len(triples):
            raise errors[0]

        return {"candidates": candidates}


class DictccApiTtsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        word, lang = input_dict["query"], input_dict["lang"]
        pairs = _LANG_SELF_LOOKUP_PAIRS.get(lang)
        if pairs is None:
            raise UnsupportedPairError(f"dictcc_api does not support language {lang!r}")
        dictcc_lang = _DICTCC_LANG_CODE[lang]

        # Query preparation only applies to Norwegian input (no English or
        # German article-stripping rule is established) — an `en`/`de`
        # self-lookup applies no variant fan-out.
        variants = query_variants(word) if lang == "nb" else [word]
        triples = [(lp, dir_, variant) for lp, dir_ in pairs for variant in variants]
        wanted_lid = _LANG_RECORDING_LID.get(lang)
        query_norm = normalize_dictcc_phrase(word)

        candidates: list[dict] = []
        seen_sha: set[str] = set()
        # Distinctness is per entry id, not per entry_type — several entries
        # can share a type and still be different senses with different
        # recordings. The id is scoped to the pair's own dataset, so the key
        # carries `lp` too.
        seen_entries: set[tuple[str, object]] = set()
        # A recording id is global across pairs (`1334012_mtbboy1993` is the
        # same take under DENO and ENNO and on every entry that shares it), so
        # one recording is fetched once and its first entry names it.
        seen_recordings: set[str] = set()
        errors: list[ProviderLookupError] = []
        # Every recording fetch that raised or came back as a text error
        # (`Error: Bot detected!`). A lookup whose candidates are empty
        # BECAUSE of these must raise, never return `[]`: cache.run_lookup
        # stores an empty success and would serve it forever.
        fetch_failures: list[ProviderLookupError] = []
        with session_scope() as db:
            for lp, dir_, variant in triples:
                # Which `term` field holds the queried language's own
                # phrase is fixed by the pair's ORDER, not by `dir` — and
                # a self-lookup's `dir` doesn't describe the query's side
                # anyway (`_LANG_SELF_LOOKUP_PAIRS` picks any valid
                # combination). `lp` is two 2-letter codes concatenated.
                source_field = "term1" if lp[:2] == dictcc_lang else "term2"
                try:
                    data = _get_json({"s": variant, "dir": dir_, "lp": lp})
                except ProviderLookupError as exc:
                    errors.append(exc)
                    continue

                translations = data.get("translations", [])
                if not translations:
                    continue

                new_entries = []
                for entry in translations:
                    entry_id = entry.get("id")
                    entry_key = (lp, entry_id)
                    if entry_id is None or entry_key in seen_entries:
                        continue
                    seen_entries.add(entry_key)
                    new_entries.append(entry)
                if not new_entries:
                    continue

                # WHICH entries actually have a human recording in the
                # target language — one batched call, not a probe per
                # entry. This is the whole reason the adapter can honour
                # "never offer computer-generated audio": `*_rec_ip`
                # silently synthesises when no recording exists, so asking
                # it is not a test of availability.
                try:
                    recs_by_entry = _fetch_recordings(lp, [e["id"] for e in new_entries])
                except ProviderLookupError as exc:
                    errors.append(exc)
                    continue

                rec_errors: list[ProviderLookupError] = []
                rec_attempts = 0
                for entry in new_entries:
                    # Only recordings in the requested language. An entry
                    # with none is skipped entirely rather than fetched —
                    # `*_rec_ip` would return a synthesised clip and label it
                    # "human".
                    recordings = [
                        r for r in recs_by_entry.get(entry["id"], ()) if r.lid == wanted_lid
                    ]
                    if not recordings:
                        continue
                    context = _entry_context(
                        entry.get("entry_type") or None, entry.get(source_field) or "",
                        query_norm, verbatim=True,
                    )
                    # One candidate per recording, each naming its speaker:
                    # `lang=rec&id=<recId>` serves exactly that recording
                    # (providers/dict/api.md, verified live 2026-11-23).
                    for rec in recordings:
                        if rec.rec_id in seen_recordings:
                            continue
                        rec_attempts += 1
                        try:
                            fetched = self._collect_recording(
                                db, candidates, seen_sha, rec=rec, lp=lp, context=context,
                            )
                        except ProviderLookupError as exc:
                            # A recording whose audio request fails is
                            # skipped, not fatal — and NOT marked seen, so a
                            # later pair/entry carrying it retries the fetch.
                            rec_errors.append(exc)
                            fetch_failures.append(exc)
                            continue
                        if not fetched:
                            fetch_failures.append(ProviderLookupError(
                                f"dict.cc audio for recording {rec.rec_id} came back as a text error"
                            ))
                            continue
                        # Only a successful fetch marks the recording done.
                        seen_recordings.add(rec.rec_id)

                # The triple only counts as failed when every recording it
                # tried failed to fetch. A triple where nothing had a
                # recording is an empty result, not an error.
                if rec_attempts and len(rec_errors) == rec_attempts:
                    errors.append(rec_errors[0])

        if errors and len(errors) == len(triples):
            raise errors[0]
        # Empty because recordings existed but could not be fetched is a
        # failure, not a result. Empty because no entry had a recording in
        # this language (no fetch attempted) stays a genuine empty result.
        if not candidates and fetch_failures:
            raise fetch_failures[0]

        return {"candidates": candidates}

    def _collect_recording(
        self, db, candidates: list[dict], seen_sha: set[str], *,
        rec: Recording, lp: str, context: str | None,
    ) -> bool:
        """Fetch ONE known human recording by its own id and append it as a
        candidate whose `voice` is the speaker's dict.cc user name.

        `lang=rec&id=<recId>` returns exactly that recording — measured live:
        the bytes equal what the entry-level `NO_rec_ip` call returned for a
        single-recording entry, and two German recordings of one entry came
        back as two different files, one of which the entry-level call never
        exposes. It is a recording id, not text, so there is nothing for
        dict.cc to synthesise from.

        Returns False when dict.cc answered with a text error instead of
        audio (so the caller can count it as a failed fetch), True otherwise.
        """
        human = self._fetch_audio({"id": rec.rec_id, "lang": "rec", "lp": lp})
        if human is None:
            return False
        sha256 = store(db, human, "audio/mpeg")
        # Content-addressed identity (audio_cache.store) is the backstop
        # dedup. Two DIFFERENT recordings of the same phrase both survive,
        # deliberately: they are different takes and the operator picks by
        # ear.
        if sha256 in seen_sha:
            return True
        seen_sha.add(sha256)
        candidate = {"sha256": sha256, "source": "human", "voice": rec.user}
        if context:
            candidate["context"] = context
        candidates.append(candidate)
        return True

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


registry.register("translations", "dictcc_api", DictccApiTranslateAdapter())
registry.register("inflections", "dictcc_api", DictccApiInflectAdapter())
registry.register("tts", "dictcc_api", DictccApiTtsAdapter())
