"""
settings_store.py — operator-settings defaults and catalogue reconciliation
(operator-settings design D1-D4). routes/settings.py is the only caller;
this module holds the logic so it's unit-testable without a Flask request.

Defaults live here, in code, not in the database (D2) — reading settings
before anything has ever been written returns these, so no caller ever has
to branch on "unconfigured" vs. "configured".
"""

from __future__ import annotations

import re

import copy

from db.models import (
    SETTINGS_THEMES,
    SETTINGS_VALUE_COLOR_CUSTOM_PATTERN,
    SETTINGS_VALUE_COLORS,
    SETTINGS_YOUTUBE_CLIP_AFTER_SEC_RANGE,
    SETTINGS_YOUTUBE_CLIP_BEFORE_SEC_RANGE,
    Settings,
)

# stabbur-editor-redesign D12: appearance. Mirrors db/models.py, whose check
# constraints are the enforced source of truth; validated here first so the
# operator gets a readable 400 instead of an IntegrityError.
THEMES = SETTINGS_THEMES
VALUE_COLORS = SETTINGS_VALUE_COLORS
VALUE_COLOR_CUSTOM_RE = re.compile(SETTINGS_VALUE_COLOR_CUSTOM_PATTERN)
DEFAULT_THEME = "auto"
DEFAULT_VALUE_COLOR = "blue"
# triage-editor-ux-fixes design D3: "autosave" extends today's Send-to-back
# behavior to Skip and Go to previous too; "manual" means none of the three
# save — only the explicit triage Save action does.
TRIAGE_NAVIGATE_SAVE_MODES = ("autosave", "manual")
DEFAULT_OVERRIDE_PREFILL = True
DEFAULT_TARGET_LANGS = ("en", "de")
DEFAULT_TRIAGE_NAVIGATE_SAVE = "autosave"
# note-list-filters NL7: Rows per page is an operator setting (D165) so it
# reads the same on every device, not a per-browser localStorage value.
NOTES_ROWS_PER_PAGE_CHOICES = (25, 50, 100, 200)
DEFAULT_NOTES_ROWS_PER_PAGE = 50
# ytdlp-client-unification follow-up: not symmetrical — independent
# before/after values. Both default to 5, matching the original hardcoded
# +/-5s until the operator tunes either one.
YOUTUBE_CLIP_BEFORE_SEC_RANGE = SETTINGS_YOUTUBE_CLIP_BEFORE_SEC_RANGE
YOUTUBE_CLIP_AFTER_SEC_RANGE = SETTINGS_YOUTUBE_CLIP_AFTER_SEC_RANGE
DEFAULT_YOUTUBE_CLIP_BEFORE_SEC = 5
DEFAULT_YOUTUBE_CLIP_AFTER_SEC = 5

# --------------------------------------------------------- triage queues --
# stabbur-triage-queues D1. A queue is a named filter set plus its own sort.
#
# The three origin queues are SYNTHESISED, not stored: they reproduce exactly
# what the origin dropdown did before this change, and keeping them out of
# storage is what makes them impossible to edit, delete, or drift from that
# definition. `builtin: True` is what the API refuses writes against.
BUILTIN_QUEUE_ORIGINS = ("import", "manual", "capture")

# The filter keys a queue may carry. Anything else is rejected rather than
# stored and silently ignored — a queue that quietly dropped a filter would
# look like a queue with different contents, which is worse than an error.
QUEUE_FILTER_KEYS = (
    "status",
    "type",
    "origin",
    "pos",
    "source_lang",
    "updated_since",
    "q",
    # note-list-filters NL5: which scopes the search matched against —
    # comma-separated, a subset of SEARCH_SCOPES; omitted means every scope.
    "scope",
    "audio_blob_presence",
    "transcription_presence",
    "inflections_presence",
    "senses_presence",
    "unsorted_examples_presence",
    "translations_presence",
    "headword_presence",
    # stabbur-senses-model: the pre-rename names, still accepted (and served
    # by the notes list as aliases) so a queue saved before the senses model
    # keeps filtering — examples_presence reads senses, lemma_presence
    # reads headword.
    "examples_presence",
    "lemma_presence",
    # stabbur-editor-redesign notes-browser delta: "Triage these" saves the
    # browser's own filters, so a queue may carry them too.
    "audio",
    "missing",
    "updated_within",
    # note-list-filters NL2: Created/Updated date ranges. A quick chip
    # (today/7d/30d) is kept RELATIVE in storage — materialised to a concrete
    # `from` date only when the queue is actually read for notes — so "7
    # days" always means the last seven days, not a frozen date window.
    "created_quick",
    "created_from",
    "created_to",
    "updated_quick",
    "updated_from",
    "updated_to",
)
SEARCH_SCOPES = ("text", "senses", "examples", "translations")
DATE_QUICK_CHIPS = ("today", "7d", "30d")

QUEUE_SORTS = (
    "best",
    *(f"{col}_{d}" for col in ("text", "type", "pos", "translation", "origin", "status", "audio", "created", "updated") for d in ("asc", "desc")),
)
DEFAULT_QUEUE_SORT = "updated_asc"
MAX_QUEUE_NAME_LENGTH = 60

# note-list-filters tasks.md 8: a queue saved before this change maps once,
# read-time, idempotently — applying it to an already-migrated queue is a
# no-op because the legacy keys it looks for are gone after the first pass.
_LEGACY_SORT_MAP = {"complete_asc": "updated_desc", "complete_desc": "updated_desc"}
_LEGACY_UPDATED_SINCE_TO_QUICK = {"24h": "today", "7d": "7d", "30d": "30d"}
_LEGACY_UPDATED_WITHIN_TO_QUICK = {"today": "today", "week": "7d", "month": "30d"}


def _migrate_queue_sort(sort: str) -> str:
    return _LEGACY_SORT_MAP.get(sort, sort)


def _migrate_queue_filters(filters: dict) -> dict:
    filters = dict(filters)
    since = filters.pop("updated_since", None)
    within = filters.pop("updated_within", None)
    has_updated_range = "updated_quick" in filters or "updated_from" in filters or "updated_to" in filters
    if not has_updated_range:
        quick = _LEGACY_UPDATED_SINCE_TO_QUICK.get(since) or _LEGACY_UPDATED_WITHIN_TO_QUICK.get(within)
        if quick:
            filters["updated_quick"] = quick
    return filters


def builtin_queues() -> list[dict]:
    """The three origin queues, exactly as the dropdown behaved: draft notes
    of one origin, oldest updated first."""
    return [
        {
            "id": f"builtin:{origin}",
            "name": origin,
            "builtin": True,
            "filters": {"status": "draft", "origin": origin},
            "sort": DEFAULT_QUEUE_SORT,
        }
        for origin in BUILTIN_QUEUE_ORIGINS
    ]


def read_queues(db) -> list[dict]:
    """Built-ins first, then the operator's own in stored order."""
    row = _row(db)
    stored = (row.triage_queues if row else None) or []
    own = []
    for q in stored:
        if not isinstance(q, dict):
            continue
        own.append(
            {
                "id": q.get("id"),
                "name": q.get("name") or "(unnamed)",
                "builtin": False,
                "filters": _migrate_queue_filters(q.get("filters") or {}),
                "sort": _migrate_queue_sort(q.get("sort") or DEFAULT_QUEUE_SORT),
            }
        )
    return builtin_queues() + own


def validate_queue(payload: dict) -> str | None:
    """Returns an error message, or None when the queue is acceptable."""
    if not isinstance(payload, dict):
        return "a queue must be an object"
    name = (payload.get("name") or "").strip()
    if not name:
        return "a queue needs a name"
    if len(name) > MAX_QUEUE_NAME_LENGTH:
        return f"a queue name must be at most {MAX_QUEUE_NAME_LENGTH} characters"

    sort = payload.get("sort") or DEFAULT_QUEUE_SORT
    if sort not in QUEUE_SORTS:
        return f"sort must be one of {list(QUEUE_SORTS)}"

    filters = payload.get("filters") or {}
    if not isinstance(filters, dict):
        return "filters must be an object"
    unknown = sorted(set(filters) - set(QUEUE_FILTER_KEYS))
    if unknown:
        return f"unknown filter(s): {unknown}"
    return None


def write_queues(db, queues: list[dict]) -> None:
    row = _row(db)
    if row is None:
        row = Settings(id=1)
        db.add(row)
    # Reassigned as a new list, not mutated in place — this is a plain
    # (non-Mutable) JSONB column, so an in-place mutation is not tracked as
    # dirty and would be silently dropped. Same reason `provider_prefs` is
    # reassigned in `write` below.
    row.triage_queues = [
        {
            "id": q["id"],
            "name": q["name"],
            "filters": q.get("filters") or {},
            "sort": q.get("sort") or DEFAULT_QUEUE_SORT,
        }
        for q in queues
    ]


def _row(db) -> Settings | None:
    return db.get(Settings, 1)


def read_scalars(db) -> dict:
    """Stored scalar preferences with defaults applied (D2) — no catalogue
    involved, since these aren't provider-ordering preferences."""
    row = _row(db)
    return {
        "override_prefill": DEFAULT_OVERRIDE_PREFILL if row is None or row.override_prefill is None else row.override_prefill,
        "default_target_langs": (row.default_target_langs if row else None) or list(DEFAULT_TARGET_LANGS),
        "triage_navigate_save": (row.triage_navigate_save if row else None) or DEFAULT_TRIAGE_NAVIGATE_SAVE,
        "theme": (row.theme if row else None) or DEFAULT_THEME,
        "value_color": (row.value_color if row else None) or DEFAULT_VALUE_COLOR,
        # No default: unset means "no custom colour picked yet".
        "value_color_custom": row.value_color_custom if row else None,
        "youtube_clip_before_sec": (row.youtube_clip_before_sec if row else None)
        or DEFAULT_YOUTUBE_CLIP_BEFORE_SEC,
        "youtube_clip_after_sec": (row.youtube_clip_after_sec if row else None)
        or DEFAULT_YOUTUBE_CLIP_AFTER_SEC,
        "notes_rows_per_page": (row.notes_rows_per_page if row else None) or DEFAULT_NOTES_ROWS_PER_PAGE,
    }


# ------------------------------------------------------ settings sections --
# stabbur-senses-model. Each Settings section is ONE JSON object in the API
# (`prefill`, `definitions`, `ipa`, `audio`, `expressions`), stored as a
# PARTIAL override in its own JSONB column and served with every default
# filled in. A PATCH carries any subset of a section; nested objects merge,
# lists and scalars replace.
#
# Provider ORDER and on/off are NOT in these objects: they stay under
# `providers.<kind>` like every other kind (definitions, expressions, ipa,
# tts, links).

SECTION_COLUMNS = {
    "prefill": "prefill_prefs",
    "definitions": "definitions_prefs",
    "ipa": "ipa_prefs",
    "audio": "audio_prefs",
    "expressions": "expressions_prefs",
}

PREFILL_CONTEXTS = ("triage", "editor")
# SM15: inflections is fixed at Stage 1 and is therefore not a choice here.
PREFILL_STAGE_KINDS = ("definitions", "ipa", "audio", "expressions")
PREFILL_STAGES = (1, 2)
# SM15: "Off or 1-30 s"; 0 is Off.
AUTO_CONTINUE_RANGE = (0, 30)

# SM30: smia's six dialects (ipa-afterfixes / tts-afterfixes), default order.
DIALECTS = ("standard", "east", "southwest", "west", "central", "north")
# SM27/SM29: dict.cc speakers carry no dialect; their place in the AUDIO
# walk is configurable, default last.
UNASSIGNED_DIALECT = "unassigned"
AUDIO_DIALECTS = (*DIALECTS, UNASSIGNED_DIALECT)

DEFINITIONS_GROUPINGS = ("provider", "pos")
EXPRESSIONS_GROUPINGS = ("provider", "expression")
DEFINITION_LANGS = ("nb", "en", "de")
# SM23: which languages each definitions provider returns, all ticked by
# default. A provider smia gains later gets every language (it is the
# operator's to untick).
DEFAULT_DEFINITION_LANGUAGES = {
    "ordbokene": ["nb"],
    "lexin": ["nb"],
    "dictcc_api": ["en", "de"],
    "dictcc_static": ["en", "de"],
    "kaikki": ["en"],
    "google": ["nb", "en", "de"],
}
# SM25: Prefill N senses / M examples each (tier-2 defaults, DECISIONS-MADE).
PREFILL_SENSES_RANGE = (1, 10)
PREFILL_EXAMPLES_RANGE = (0, 10)
DEFAULT_PREFILL_SENSES = 3
DEFAULT_PREFILL_EXAMPLES = 2

SECTION_DEFAULTS = {
    "prefill": {
        "on_open": {"triage": True, "editor": False},
        "inflection_gate": True,
        "auto_continue": {"triage": 0, "editor": 0},
        # editor-panel-nav PN2: on a phone, the gate's Continue (pressed,
        # Enter, or automatic) switches the editor from the Word tab to the
        # Sound tab, per context. Default on; off keeps today's behaviour.
        "next_tab_after_continue": {"triage": True, "editor": True},
        "stages": {kind: 2 for kind in PREFILL_STAGE_KINDS},
    },
    "definitions": {
        "languages": {},  # filled per provider at read time
        "grouping": "provider",
        "prefill_senses": DEFAULT_PREFILL_SENSES,
        "prefill_examples": DEFAULT_PREFILL_EXAMPLES,
    },
    "ipa": {"dialects": {"order": list(DIALECTS), "disabled": []}},
    "audio": {"dialects": {"order": list(AUDIO_DIALECTS), "disabled": []}},
    "expressions": {"grouping": "provider"},
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _resolve_dialects(stored: dict, known: tuple[str, ...]) -> dict:
    """Same reconciliation as providers (D3): known dialects in stored
    order, any missing one appended, unknown names dropped."""
    order = [d for d in (stored.get("order") or []) if d in known]
    order += [d for d in known if d not in order]
    disabled = [d for d in order if d in set(stored.get("disabled") or [])]
    return {"order": order, "disabled": disabled}


def available_definition_languages(definition_providers: list[str]) -> dict:
    """SM23: the languages each definitions provider returns (the chips),
    in nb, en, de order — every language for a provider this table does
    not name yet."""
    return {p: list(DEFAULT_DEFINITION_LANGUAGES.get(p, DEFINITION_LANGS)) for p in definition_providers}


def read_sections(db, definition_providers: list[str]) -> dict:
    """Every section with its defaults filled in. `definition_providers` is
    the effective definitions provider order, so the language chips cover
    exactly the providers the Settings list shows."""
    row = _row(db)
    out = {}
    for section, column in SECTION_COLUMNS.items():
        stored = (getattr(row, column) if row else None) or {}
        out[section] = _deep_merge(SECTION_DEFAULTS[section], stored)
    langs = out["definitions"]["languages"]
    out["definitions"]["languages"] = {
        p: list(langs.get(p, DEFAULT_DEFINITION_LANGUAGES.get(p, list(DEFINITION_LANGS))))
        for p in (*definition_providers, *[p for p in langs if p not in definition_providers])
    }
    out["ipa"]["dialects"] = _resolve_dialects(out["ipa"]["dialects"], DIALECTS)
    out["audio"]["dialects"] = _resolve_dialects(out["audio"]["dialects"], AUDIO_DIALECTS)
    return out


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_keys(obj, allowed, where) -> str | None:
    if not isinstance(obj, dict):
        return f"{where} must be an object"
    unknown = sorted(set(obj) - set(allowed))
    if unknown:
        return f"unknown key(s) in {where}: {unknown}"
    return None


def _check_dialects(value, known, where) -> str | None:
    error = _check_keys(value, ("order", "disabled"), where)
    if error:
        return error
    for key in ("order", "disabled"):
        if key in value:
            items = value[key]
            if not isinstance(items, list) or not all(isinstance(d, str) for d in items):
                return f"{where}.{key} must be a list of dialect names"
            bad = [d for d in items if d not in known]
            if bad:
                return f"{where}.{key}: unknown dialect(s) {bad}; must be from {list(known)}"
            if len(items) != len(set(items)):
                return f"{where}.{key} must not repeat a dialect"
    return None


def validate_section(section: str, value) -> str | None:
    """Validates one PATCH fragment of a section. Returns an error or None."""
    if section == "prefill":
        error = _check_keys(
            value,
            ("on_open", "inflection_gate", "auto_continue", "next_tab_after_continue", "stages"),
            "prefill",
        )
        if error:
            return error
        for key in ("on_open", "auto_continue", "next_tab_after_continue"):
            if key in value:
                error = _check_keys(value[key], PREFILL_CONTEXTS, f"prefill.{key}")
                if error:
                    return error
        for ctx, on in (value.get("on_open") or {}).items():
            if not isinstance(on, bool):
                return f"prefill.on_open.{ctx} must be a boolean"
        for ctx, on in (value.get("next_tab_after_continue") or {}).items():
            if not isinstance(on, bool):
                return f"prefill.next_tab_after_continue.{ctx} must be a boolean"
        if "inflection_gate" in value and not isinstance(value["inflection_gate"], bool):
            return "prefill.inflection_gate must be a boolean"
        lo, hi = AUTO_CONTINUE_RANGE
        for ctx, secs in (value.get("auto_continue") or {}).items():
            if not _is_int(secs) or not (lo <= secs <= hi):
                return f"prefill.auto_continue.{ctx} must be an integer between {lo} (Off) and {hi}"
        if "stages" in value:
            error = _check_keys(value["stages"], PREFILL_STAGE_KINDS, "prefill.stages")
            if error:
                return error
            for kind, stage in value["stages"].items():
                if stage not in PREFILL_STAGES or isinstance(stage, bool):
                    return f"prefill.stages.{kind} must be 1 or 2"
        return None
    if section == "definitions":
        error = _check_keys(value, ("languages", "grouping", "prefill_senses", "prefill_examples"), "definitions")
        if error:
            return error
        if "languages" in value:
            if not isinstance(value["languages"], dict):
                return "definitions.languages must be an object keyed by provider"
            for provider, langs in value["languages"].items():
                if provider not in DEFAULT_DEFINITION_LANGUAGES:
                    return f"definitions.languages: unknown provider {provider!r}; must be one of {list(DEFAULT_DEFINITION_LANGUAGES)}"
                if not isinstance(langs, list) or not all(isinstance(lang, str) and lang for lang in langs):
                    return f"definitions.languages.{provider} must be a list of language codes"
                allowed = DEFAULT_DEFINITION_LANGUAGES[provider]
                bad = [lang for lang in langs if lang not in allowed]
                if bad:
                    return f"definitions.languages.{provider}: unknown language(s) {bad}; {provider} returns {allowed}"
        if "grouping" in value and value["grouping"] not in DEFINITIONS_GROUPINGS:
            return f"definitions.grouping must be one of {list(DEFINITIONS_GROUPINGS)}"
        for key, (lo, hi) in (("prefill_senses", PREFILL_SENSES_RANGE), ("prefill_examples", PREFILL_EXAMPLES_RANGE)):
            if key in value and (not _is_int(value[key]) or not (lo <= value[key] <= hi)):
                return f"definitions.{key} must be an integer between {lo} and {hi}"
        return None
    if section in ("ipa", "audio"):
        error = _check_keys(value, ("dialects",), section)
        if error:
            return error
        if "dialects" in value:
            return _check_dialects(
                value["dialects"], DIALECTS if section == "ipa" else AUDIO_DIALECTS, f"{section}.dialects"
            )
        return None
    if section == "expressions":
        error = _check_keys(value, ("grouping",), "expressions")
        if error:
            return error
        if "grouping" in value and value["grouping"] not in EXPRESSIONS_GROUPINGS:
            return f"expressions.grouping must be one of {list(EXPRESSIONS_GROUPINGS)}"
        return None
    return f"unknown settings section {section!r}"


# ---------------------------------------------------- provider defaults --
# stabbur-senses-model: the order a kind starts at before the operator has
# ever saved one (a stored order always wins). Catalogue providers missing
# here are appended after, as before; names smia does not list are skipped.
DEFAULT_PROVIDER_ORDER = {
    # SM-C (setup): ordbokene, lexin, dictcc_api, kaikki, google.
    "definitions": ["ordbokene", "lexin", "dictcc_api", "kaikki", "google"],
    "expressions": ["ordbokene", "lexin", "dictcc_api", "kaikki"],
    "links": ["forvo", "filmot"],
    # SM-E03 reads google as the default first machine provider.
    "translations": ["google", "bing", "deepl"],
}
# Providers a kind must never list, even if a stale smia catalogue (or a
# stored order) still names them: dict.cc left inflections (SM17); dict.cc
# and lexin left /translations for /definitions (SM33); forvo and filmot left
# /tts for /links (SM30).
#
# CORRECTED 2026-12-15. `tts` read `("forvo", "filmot")` and that is why
# `forvo` would not appear under Audio however long you waited: this list is
# applied to smia's catalogue on EVERY read, so no amount of cache expiry
# could ever surface it. The TTL was never the problem.
#
# SM30's ground for excluding forvo is gone — smia's `link-providers`
# change gave it a real API, and it is a `/tts` provider again (and still a
# `links` one). The exclusion stands for the filmot providers, which still
# have no API and can only ever hand back a URL.
#
# READ THIS BEFORE ADDING A NAME HERE: a hardcoded denylist is a claim about
# another service that this file cannot verify, and it fails SILENTLY and
# PERMANENTLY when the claim expires — there is no error, no log line, and
# no operator-visible difference from "smia does not offer it". Exclude a
# provider only when listing it would be WRONG for stabbur's own reasons
# (the kind means something different here), never as a way of tracking
# what smia happens to register today. smia's catalogue is the source of
# truth for that, and it already answers the question.
_DICTCC = ("dictcc", "dictcc_api", "dictcc_static")
EXCLUDED_PROVIDERS = {
    "inflections": _DICTCC,
    "pos": _DICTCC,
    "translations": (*_DICTCC, "lexin"),
    "tts": ("filmot", "filmot_channels"),
}


def resolve_kind_order(stored: dict, catalogue_providers: list[str]) -> dict:
    """design D3: known providers in stored order first (a vanished one is
    skipped, not an error, with its position and enabled state retained in
    storage so it resumes its place if it returns); a catalogue provider
    absent from the stored order is appended at the end, enabled. The
    primary is derived as the first enabled provider in the effective
    order — never stored separately (D3/2.4)."""
    stored_order = stored.get("order") or []
    stored_disabled = set(stored.get("disabled") or [])
    catalogue_set = set(catalogue_providers or [])

    effective = [p for p in stored_order if p in catalogue_set]
    effective += [p for p in (catalogue_providers or []) if p not in stored_order]

    disabled = sorted(stored_disabled & set(effective))
    primary = next((p for p in effective if p not in stored_disabled), None)

    return {"order": effective, "disabled": disabled, "primary": primary}


def stored_kinds_with_prefix(db, prefix: str) -> list[str]:
    """Stored provider-preference keys under a namespace, in stored order.
    stabbur-editor-fixes D4 uses it to keep serving a per-language
    translations order for a language the operator has removed from their
    target languages, so re-adding the language restores its order."""
    row = _row(db)
    prefs = (row.provider_prefs if row else None) or {}
    return [kind for kind in prefs if kind.startswith(prefix)]


def _stored_for_kind(prefs: dict, kind: str) -> dict:
    """What a kind's stored preference is, with one inheritance rule
    (stabbur-editor-fixes D4): a NAMESPACED kind ("translations:de") that has
    never been written falls back to its namespace's own preference
    ("translations"), so a newly configured language starts at the order the
    operator already has rather than at the raw catalogue order. A stored
    empty dict is not "never written" — only a missing key is."""
    if kind in prefs:
        return prefs[kind] or {}
    base = kind.split(":", 1)[0]
    if ":" in kind and base in prefs:
        return prefs.get(base, {}) or {}
    if base in DEFAULT_PROVIDER_ORDER:
        return {"order": list(DEFAULT_PROVIDER_ORDER[base])}
    return {}


def resolve_providers(db, catalogue: dict, kinds: tuple[str, ...]) -> dict:
    """Reconciles every kind stabbur proxies against smia's live catalogue
    (D3 — "every time the ordering is used"; reading settings counts). A
    kind absent from `catalogue` (e.g. smia unreachable) reconciles against
    an empty catalogue, which still resolves cleanly via resolve_kind_order
    — it just means nothing new gets appended this time."""
    row = _row(db)
    provider_prefs = (row.provider_prefs if row else None) or {}
    out = {}
    for kind in kinds:
        excluded = set(EXCLUDED_PROVIDERS.get(kind.split(":", 1)[0], ()))
        listed = [p for p in catalogue.get(kind, []) if p not in excluded]
        out[kind] = resolve_kind_order(_stored_for_kind(provider_prefs, kind), listed)
    return out


def write(db, updates: dict, kinds: tuple[str, ...]) -> None:
    """Partial update (3.2): only the keys present in `updates` are
    touched; everything else — including other kinds' provider ordering —
    is left at its stored or default value (6.2)."""
    row = _row(db)
    if row is None:
        row = Settings(id=1)
        db.add(row)

    if "override_prefill" in updates:
        row.override_prefill = updates["override_prefill"]
    if "default_target_langs" in updates:
        row.default_target_langs = updates["default_target_langs"]
    for key in (
        "triage_navigate_save", "theme", "value_color", "value_color_custom",
        "youtube_clip_before_sec", "youtube_clip_after_sec", "notes_rows_per_page",
    ):
        if key in updates:
            setattr(row, key, updates[key])

    for section, column in SECTION_COLUMNS.items():
        if section in updates:
            # Merged into what is stored (a PATCH is partial), reassigned as
            # a new object so the plain JSONB column is tracked as dirty.
            setattr(row, column, _deep_merge(getattr(row, column) or {}, updates[section]))

    if "providers" in updates:
        # Reassigned as a new dict (not mutated in place) so SQLAlchemy's
        # plain (non-Mutable) JSONB column tracks the change as dirty.
        prefs = dict(row.provider_prefs or {})
        for kind, kind_update in updates["providers"].items():
            if kind not in kinds:
                continue
            existing = dict(prefs.get(kind, {}))
            if "order" in kind_update:
                existing["order"] = kind_update["order"]
            if "disabled" in kind_update:
                existing["disabled"] = kind_update["disabled"]
            prefs[kind] = existing
        row.provider_prefs = prefs

    db.flush()
