"""
routes/notes.py — the authoring CRUD (`notes-authoring` spec, design.md
D-N3) and the one-directional read API (`notes-read-api` spec, D-N4) that
`mjolnir/hub` pulls from.
"""

from __future__ import annotations

import copy
import datetime
import json

from flask import jsonify, request
from sqlalchemy import Text, and_, case, cast, func, literal, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.types import UserDefinedType

import similarity
import smia_client
from db.models import (
    NOTE_ORIGINS,
    NOTE_STATUSES,
    NOTE_TYPES,
    SENSE_NOTE_TYPES,
    TRANSLATION_NOTE_TYPES,
    VARIANT_NOTE_TYPES,
    GrammarRule,
    Note,
)
from db.session import session_scope

# similar-notes-merge tasks.md 4.2: fields a merge may copy from a related
# note into the survivor. Deliberately excludes `status`, `origin`, and
# `import_ref` — status governs which note survives (design D3) and
# origin/import_ref are immutable provenance (note-origin-provenance D5),
# neither of which a field-level take should be able to touch.
MERGE_TAKE_FIELDS = (
    "text",
    "translations",
    "transcription",
    "pos",
    "headword",
    "inflections",
    "senses",
    "unsorted_examples",
    "audio_blob",
    "audio_sel_ms",
)

# stabbur-merge-fixes D2: a take is either additive or replacive, fixed per
# field. `translations` and `examples` add (stabbur-editor-redesign D10:
# `examples` took over the old context text's additive role) — the survivor's own value is
# never discarded, because combining two drafts' knowledge is the point of a
# merge. Text and inflections JOIN (stabbur-small-fixes D2, superseding this
# comment's earlier "a paradigm is one coherent object" reasoning: the
# operator wants spelling variants kept side by side, slot by slot) — see
# `_join_take_value`. Everything else replaces. Declared here so the
# distinction is readable without tracing the merge loop; the loop below is
# what enforces it.
# stabbur-senses-model: `senses` and `unsorted_examples` replaced `examples`
# and are additive the same way — a taken sense is appended unless the
# survivor already holds that exact sense; a tray example unless its
# sentence is already there.
MERGE_ADDITIVE_FIELDS = ("translations", "senses", "unsorted_examples")

# stabbur-merge-fixes D1: the fields the merge request may carry as the
# survivor's current (unsaved) form state. The same set `patch_note` accepts
# — a merge saves the open form exactly the way Save would, then applies the
# takes on top. `origin`/`import_ref` are absent on purpose: immutable
# provenance (design.md D5), enforced below as well.
MERGE_SURVIVOR_VALUE_FIELDS = (
    "type",
    "source_lang",
    "text",
    "status",
    "capture_id",
    "translations",
    "transcription",
    "pos",
    "headword",
    "inflections",
    "variants",
    "senses",
    "unsorted_examples",
    "audio_blob",
    "audio_sel_ms",
    "grammar_rule_id",
)

# The fields `patch_note` writes — the same set a merge may carry as form
# state for either side (survivor or absorbed).
PATCHABLE_FIELDS = MERGE_SURVIVOR_VALUE_FIELDS

# stabbur-editor-redesign D11: every authored field a duplicate copies.
# Status (always draft) and provenance (always manual, unlinked) are set by
# the route instead.
DUPLICATED_FIELDS = (
    "type",
    "source_lang",
    "text",
    "translations",
    "transcription",
    "pos",
    "headword",
    "inflections",
    "variants",
    "senses",
    "unsorted_examples",
    "audio_blob",
    "audio_sel_ms",
    "grammar_rule_id",
)


def copy_value(value):
    """A deep-enough copy of a JSONB value so the copy never shares a list
    or dict object with the original's in-session state."""
    return copy.deepcopy(value)


SIMILAR_NOTES_SIGNAL_LABELS = {
    "spelling": "spelled alike",
    "morphology": "same word family",
    "semantic": "related",
    # notes-additional-features NA5 / D175: a shared spelling via a variant.
    "variant": "spelling variant",
}

# stabbur-triage-queues task 1.2: the fields a saved queue can filter on by
# presence, mapped to their column. Three-state (`any` / `missing` / `has`).
#
# "missing" is deliberately NOT just `IS NULL`. `inflections` and
# `translations` are NOT NULL columns, so their empty value (`{}` / `[]`) is
# the only reachable missing state; the rest are nullable, so for those both
# NULL and the empty string are real and both count. Keying off nullability
# would make the sweep queues silently skip exactly the notes they exist to
# find — a note whose `inflections` is `{}` is missing inflections by any
# reading the operator would recognise (design D2).
FIELD_PRESENCE_FILTERS = (
    "audio_blob",
    "transcription",
    "inflections",
    "senses",
    "unsorted_examples",
    "translations",
    "headword",
)
# stabbur-senses-model: queues saved before the rename carry
# `examples_presence` / `lemma_presence`; they keep filtering, on the field
# that replaced each.
FIELD_PRESENCE_ALIASES = {"examples": "senses", "lemma": "headword"}
FIELD_PRESENCE_STATES = ("any", "missing", "has")

# Paging (design D4). A bounded default so the response stays small whatever
# the note count, and a hard ceiling so a hand-typed limit cannot ask for
# everything and undo the point of paging.
DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 200

UPDATED_SINCE_WINDOWS = {
    "24h": datetime.timedelta(hours=24),
    "7d": datetime.timedelta(days=7),
    "30d": datetime.timedelta(days=30),
}


def _is_missing(column):
    """The `missing` predicate for one column: SQL NULL, or empty for its
    type. JSONB columns compare against their own empty literal; text
    columns against the empty string."""
    name = column.key
    if name in ("inflections",):
        return or_(column.is_(None), cast(column, Text) == "{}")
    if name in ("translations", "senses", "unsorted_examples"):
        return or_(column.is_(None), cast(column, Text) == "[]")
    return or_(column.is_(None), column == "")


def _filled(column):
    return case((_is_missing(column), 0), else_=1)


# The notes browser's multi-value filters: a comma-separated list (repeating
# the parameter works too). "missing" names a field the operator wants
# EMPTY; several are ANDed.
MISSING_FILTER_FIELDS = {
    "ipa": "transcription",
    "translations": "translations",
    "senses": "senses",
    "headword": "headword",
    # Pre-rename names (stabbur-senses-model), kept for saved queues.
    "examples": "senses",
    "lemma": "headword",
}
AUDIO_FILTER_STATES = ("has", "none")
# Rolling windows, like `updated_since` (and the same lengths): "today" is
# the last 24 hours, not since a midnight in some timezone.
UPDATED_WITHIN_WINDOWS = {
    "today": datetime.timedelta(hours=24),
    "week": datetime.timedelta(days=7),
    "month": datetime.timedelta(days=30),
}

# note-list-filters NL4/NL5: sorting by any of the nine columns, either
# direction, server-side (so paging stays consistent), plus the "best
# match" relevance order used while a search term is present and no column
# has been picked. `translation` mirrors ui.js's `glossOf` well enough for
# sorting (first sense's definition, falling back to the first
# translation) without needing jsonb key-order guarantees for anything
# load-bearing — it is a sort tiebreak, not a search match.
class _JSONPath(UserDefinedType):
    """Postgres' `jsonpath` type — no SQLAlchemy built-in exists for it."""

    cache_ok = True

    def get_col_spec(self, **kw):
        return "jsonpath"


_REGEX_SPECIAL = set(".^$*+?()[]{}\\|")


def _regex_escape(value: str) -> str:
    """Escapes a plain substring for jsonpath's `like_regex`, so a search
    term is matched literally rather than as a pattern."""
    return "".join(f"\\{c}" if c in _REGEX_SPECIAL else c for c in value)


def _like_escape(value: str) -> str:
    """Escapes SQL LIKE/ILIKE wildcards so a literal `%` or `_` in a search
    term is matched literally, not as a wildcard."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _jsonpath_string_literal(value: str) -> str:
    """Escapes `value` as a double-quoted jsonpath string literal (backslash
    and `"` are the only characters jsonpath's string-literal grammar
    requires escaped)."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _jsonb_value_match(column, path_template: str, pattern: str):
    """True when some STRING VALUE — never a key — reached by the path
    contains `pattern`, case-insensitively. A jsonpath filter's `@` only
    ever binds to a member's VALUE or an array element, never to an object
    key, which is what keeps this from ever matching a stored key name
    (NL5's "definition" scenario).

    Postgres' jsonpath grammar requires `like_regex`'s pattern to be a
    STRING LITERAL — unlike every other jsonpath operand, it cannot be a
    `vars` reference (confirmed against PG17: `like_regex $pattern` is a
    syntax error, not a runtime one). So the pattern is interpolated into
    the path text itself, as a properly escaped jsonpath string literal —
    `path_template` takes a `{pattern}` placeholder for exactly that
    literal, never the raw pattern, so this can't be reshaped into
    anything other than the `like_regex` operand."""
    path = path_template.format(pattern=_jsonpath_string_literal(pattern))
    return func.jsonb_path_exists(column, cast(literal(path), _JSONPath()))


SEARCH_SCOPES = ("text", "senses", "examples", "translations")


def _search_scope_predicate(scope: str, pattern: str, like: str):
    if scope == "text":
        # notes-additional-features NA5: a word note's alternative spellings
        # (headword and paradigm forms) are matched like its own headword.
        variant_match = and_(
            Note.type.in_(VARIANT_NOTE_TYPES),
            _jsonb_value_match(
                Note.variants,
                '$[*].headword ? (@.type() == "string" && @ like_regex {pattern} flag "i")',
                pattern,
            )
            | _jsonb_value_match(
                Note.variants,
                '$[*].inflections.* ? (@.type() == "string" && @ like_regex {pattern} flag "i")',
                pattern,
            ),
        )
        return or_(Note.text.ilike(like, escape="\\"), Note.headword.ilike(like, escape="\\"), variant_match)
    if scope == "senses":
        # senses[].definition is {lang: [pill, ...]} — every pill string,
        # never a language key.
        return _jsonb_value_match(
            Note.senses,
            '$[*].definition.*[*] ? (@.type() == "string" && @ like_regex {pattern} flag "i")',
            pattern,
        )
    if scope == "examples":
        return or_(
            _jsonb_value_match(
                Note.senses,
                '$[*].examples[*].* ? (@.type() == "string" && @ like_regex {pattern} flag "i")',
                pattern,
            ),
            _jsonb_value_match(
                Note.unsorted_examples,
                '$[*].* ? (@.type() == "string" && @ like_regex {pattern} flag "i")',
                pattern,
            ),
        )
    if scope == "translations":
        return _jsonb_value_match(
            Note.translations,
            '$[*].text ? (@.type() == "string" && @ like_regex {pattern} flag "i")',
            pattern,
        )
    raise ValueError(scope)


def _parse_date_bound(value: str, field: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO date (YYYY-MM-DD)") from exc


def _date_range_clauses(column, from_date, to_date):
    """Inclusive-day range on a UTC timestamp column: `from` is that day's
    midnight, `to` is the midnight of the day AFTER (exclusive), so the
    whole `to` day counts."""
    clauses = []
    if from_date is not None:
        clauses.append(column >= datetime.datetime.combine(from_date, datetime.time.min, tzinfo=datetime.timezone.utc))
    if to_date is not None:
        day_after = to_date + datetime.timedelta(days=1)
        clauses.append(column < datetime.datetime.combine(day_after, datetime.time.min, tzinfo=datetime.timezone.utc))
    return clauses


TRANSLATION_SORT_EXPR = func.lower(
    func.coalesce(
        Note.senses[0]["definition"]["nb"].astext,
        Note.translations[0]["text"].astext,
        literal(""),
    )
)

SORT_COLUMNS = {
    "text": Note.text,
    "type": Note.type,
    "pos": Note.pos,
    "translation": TRANSLATION_SORT_EXPR,
    "origin": Note.origin,
    "status": Note.status,
    "audio": _filled(Note.audio_blob),
    "created": Note.created_at,
    "updated": Note.updated_at,
}
# NL4: Created, Updated and Audio start descending (the UI's first click);
# every other column starts ascending.
SORT_DESCENDING_FIRST = {"created", "updated", "audio"}


def _column_order(column: str, direction: str):
    expr = SORT_COLUMNS[column]
    primary = expr.desc() if direction == "desc" else expr.asc()
    # NL4: ties are always broken by text A-Z — except on the text column
    # itself, which needs no tiebreak.
    return (primary,) if column == "text" else (primary, Note.text.asc())


AUTHORING_SORTS = {f"{col}_{d}": _column_order(col, d) for col in SORT_COLUMNS for d in ("asc", "desc")}
# note-list-filters NL6: the Complete column/bar/sorts are retired. A
# `complete_*` sort — a stale bookmark, or a queue not yet read through
# settings_store's migration — reads as the same thing that migration maps
# it to (Updated, newest first), so this endpoint never 400s on one.
AUTHORING_SORTS["complete_asc"] = AUTHORING_SORTS["updated_desc"]
AUTHORING_SORTS["complete_desc"] = AUTHORING_SORTS["updated_desc"]

REQUIRED_CREATE_FIELDS = ("type", "source_lang", "text")

# Every field in design.md D-N4's exact response shape, in that order.
READ_API_FIELDS = (
    "id",
    "created_at",
    "capture_id",
    "type",
    "source_lang",
    "text",
    "translations",
    "transcription",
    "pos",
    "headword",
    "inflections",
    "variants",
    "senses",
    "unsorted_examples",
    "audio_blob",
    "audio_sel_ms",
    "grammar_rule_id",
    "status",
)


def _iso(dt: datetime.datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


def _serialize_public(note: Note) -> dict:
    """The exact `notes-read-api` contract (D-N4) — no more, no less.
    stabbur-senses-model SM11: `headword`, `senses` and `unsorted_examples`
    replace `lemma` and `examples`, and a word note returns `translations:
    []` — its meaning is its senses. A word note may still STORE
    translations (a type change hides, never deletes, SM7); the authoring
    API returns them, the read contract does not."""
    return {
        "id": note.id,
        "created_at": _iso(note.created_at),
        "capture_id": note.capture_id,
        "type": note.type,
        "source_lang": note.source_lang,
        "text": note.text,
        "translations": (note.translations or []) if note.type in TRANSLATION_NOTE_TYPES else [],
        "transcription": note.transcription,
        "pos": note.pos,
        "headword": note.headword,
        "inflections": note.inflections,
        # notes-additional-features NA5 / D175: a word note's alternative
        # spellings; `[]` on every other type (stored values stay, hidden).
        "variants": (note.variants or []) if note.type in VARIANT_NOTE_TYPES else [],
        "senses": note.senses or [],
        "unsorted_examples": note.unsorted_examples or [],
        "audio_blob": note.audio_blob,
        "audio_sel_ms": note.audio_sel_ms,
        "grammar_rule_id": note.grammar_rule_id,
        "status": note.status,
    }


def _serialize_authoring(note: Note) -> dict:
    """The authoring surface's own representation — a superset of the
    public contract with the fields an editor needs (`seq`, `updated_at`,
    tombstone state) that `notes-read-api` deliberately does not expose."""
    data = _serialize_public(note)
    # The editor needs the STORED translations of every type, so a type
    # change back to one that uses them shows them again (SM7).
    data["translations"] = note.translations or []
    data["variants"] = note.variants or []
    data["seq"] = note.seq
    data["updated_at"] = _iso(note.updated_at)
    data["deleted_at"] = _iso(note.deleted_at)
    data["origin"] = note.origin
    data["import_ref"] = note.import_ref
    return data


# stabbur-senses-model SM17: slot values are stored AS SMIA SENDS THEM —
# `å kaste` in infinitiv, `har kastet` in perfektum, `kastet/kasta` variants.
# This used to strip those markers and keep only the first superlativ
# variant (triage-editor-ux-fixes); that is retired. What remains is a
# defensive copy, so a merge never shares a dict with another note's state.
def _normalize_inflections(inflections: dict | None) -> dict:
    return dict(inflections or {})


# A "take translations" wholesale-replacing the survivor's own list (the
# way every other take field works, since those are single-value fields)
# would silently drop any translation the survivor already had — a merge
# is supposed to combine two drafts' knowledge, not pick a winner for a
# list-shaped field. stabbur-editor-redesign D7/D10: translations are always
# separate rows, so an incoming row is appended unless the survivor already
# has that exact translation (same language, case-insensitively; same
# trimmed text). No row is ever joined onto another with a separator.
def _merge_translation_lists(existing: list | None, incoming: list | None) -> list:
    merged = [dict(e) for e in (existing or []) if isinstance(e, dict)]
    seen = {((e.get("lang") or "").lower(), (e.get("text") or "").strip()) for e in merged}
    for item in incoming or []:
        if not isinstance(item, dict):
            continue
        lang, text = item.get("lang"), item.get("text")
        if lang is None or text is None:
            continue
        key = (lang.lower(), text.strip())
        if key in seen:
            continue
        seen.add(key)
        merged.append({"lang": lang, "text": text})
    return merged


# stabbur-senses-model: the senses and the Unsorted tray are lists, so the
# incoming items are appended in order, skipping any the survivor already
# holds EXACTLY (same JSON) or this merge already brought across. A sense
# that differs in one character is a different sense — merging two senses
# into one is the operator's gesture in the editor (SM21), never a guess here.
def _sense_is_empty(sense) -> bool:
    """stabbur-refurbishing-fixes D8: no pill in any language after trimming
    and no examples. The same rule `_clean_senses` applies on every write."""
    if not isinstance(sense, dict):
        return False
    definition = sense.get("definition") or {}
    has_pill = isinstance(definition, dict) and any(
        isinstance(pills, list) and any(isinstance(p, str) and p.strip() for p in pills) for pills in definition.values()
    )
    return not has_pill and not (sense.get("examples") or [])


def _merge_sense_lists(existing: list | None, incoming: list | None) -> list:
    # A taken sense list can carry an empty sense stored before D8; a merge
    # does not pass through `_clean_senses`, so it drops them here.
    merged = [copy_value(e) for e in (existing or []) if not _sense_is_empty(e)]
    seen = {_json_key(e) for e in merged}
    for item in incoming or []:
        if _sense_is_empty(item):
            continue
        key = _json_key(item)
        if key in seen:
            continue
        seen.add(key)
        merged.append(copy_value(item))
    return merged


def _merge_example_lists(existing: list | None, incoming: list | None) -> list:
    """Unsorted tray: an incoming example whose (trimmed) `nb` sentence the
    tray already holds is skipped. Near-duplicates are left alone."""
    merged = [copy_value(e) for e in (existing or [])]
    seen = {(e.get("nb") or "").strip() for e in merged if isinstance(e, dict)}
    for item in incoming or []:
        if not isinstance(item, dict) or not (item.get("nb") or "").strip():
            continue
        if item["nb"].strip() in seen:
            continue
        seen.add(item["nb"].strip())
        merged.append(copy_value(item))
    return merged


def _json_key(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


# stabbur-small-fixes D2: text and every inflection slot are JOINED by a
# merge take, not replaced — spelling variants are kept side by side as
# "kept / taken". A taken value the kept one already holds as one of its
# "/"-separated parts (or vice versa), compared ignoring case and
# whitespace runs, adds nothing; an empty side simply yields the other.
MERGE_JOIN_SEPARATOR = " / "


def _join_part_key(value: str) -> str:
    return " ".join(value.split()).lower()


def _join_parts(value: str) -> set:
    return {_join_part_key(part) for part in value.split("/") if part.strip()}


def _join_take_value(kept, taken):
    kept_s = kept if isinstance(kept, str) else ("" if kept is None else str(kept))
    taken_s = taken if isinstance(taken, str) else ("" if taken is None else str(taken))
    if not kept_s.strip():
        return taken
    if not taken_s.strip():
        return kept
    if _join_part_key(kept_s) in _join_parts(taken_s) or _join_part_key(taken_s) in _join_parts(kept_s):
        return kept
    return f"{kept_s.strip()}{MERGE_JOIN_SEPARATOR}{taken_s.strip()}"


def _join_inflections(kept: dict | None, taken: dict | None) -> dict:
    """Slot by slot over the union of both notes' keys (survivor's order
    first, then slots only the taken paradigm has)."""
    kept = kept or {}
    taken = taken or {}
    out = {}
    for key in list(kept.keys()) + [k for k in taken.keys() if k not in kept]:
        out[key] = _join_take_value(kept.get(key), taken.get(key))
    return out


# stabbur-senses-model: the two pre-rename fields. A client still sending
# them would otherwise have the value silently dropped — refused instead,
# with the name that replaced it.
RETIRED_FIELDS = {
    "lemma": "lemma was renamed headword (stabbur-senses-model SM8)",
    "examples": "examples was replaced by senses[].examples and unsorted_examples (stabbur-senses-model SM1/SM3)",
}
SENSE_KEYS = ("definition", "complement", "examples", "provider")

# senses-editor-rehaul SR1: a definition pill compares trimmed,
# case-folded, with one leading article/"to" dropped — `a duck` = `duck`.
# Shared with the migration (alembic/versions/a3f9c2d7e1b4) so the two
# never drift; the UI mirrors this exact rule in ui.js.
PILL_ARTICLES = ("a", "an", "the", "to", "der", "die", "das", "ein", "eine")


def pill_key(text: str) -> str:
    key = " ".join((text or "").split()).lower()
    for article in PILL_ARTICLES:
        prefix = f"{article} "
        if key.startswith(prefix) and len(key) > len(prefix):
            return key[len(prefix):]
    return key


def _retired_field_error(body: dict) -> str | None:
    for field, message in RETIRED_FIELDS.items():
        if field in body:
            return message
    return None


def _clean_example(item, where: str):
    """An example is {nb, <lang>?...}: `nb` required and non-empty, every
    other language optional. Empty optional languages are dropped. Returns
    (cleaned, error)."""
    if not isinstance(item, dict):
        return None, f"{where} must be an object {{nb, en?, de?}}"
    if not isinstance(item.get("nb"), str) or not item["nb"].strip():
        return None, f"{where} needs a non-empty nb sentence"
    out = {}
    for lang, text in item.items():
        if not isinstance(lang, str) or not isinstance(text, str):
            return None, f"{where}: every language value must be a string"
        if text.strip():
            out[lang] = text
    return out, None


def _clean_definition_pills(value, where):
    """senses-editor-rehaul SR1: a definition language is a LIST of pills,
    never a joined string — a bare string is refused (that shape retired
    with D172/D173). Each pill is trimmed; an empty one is dropped. A pill
    equal (`pill_key`) to one already kept for this language is dropped
    too, so a client cannot write the same synonym twice under two
    spellings. Returns (pills, error); pills is `None`/`[]` when the
    language ends up empty, meaning the caller drops the key."""
    if not isinstance(value, list):
        return None, f"{where} must be a list of strings, not a joined string"
    pills = []
    seen = set()
    for item in value:
        if not isinstance(item, str):
            return None, f"{where}: every pill must be a string"
        text = item.strip()
        if not text:
            continue
        key = pill_key(text)
        if key in seen:
            continue
        seen.add(key)
        pills.append(text)
    return pills, None


def _clean_senses(value):
    """notes-schema (SM1, amended by senses-editor-rehaul SR1): an ordered
    list of {definition: {lang: [pill, ...]}, complement?, examples:
    [example], provider?}. Normalised on the way in: an empty
    complement/provider key is ABSENT (SM-C10), a language with no pills
    left is dropped, and smia's `labels` are never stored (SM24) — a
    picking aid copied along with a suggestion is discarded here rather
    than refused. Any other key is refused. Returns (cleaned, error)."""
    if not isinstance(value, list):
        return None, "senses must be a list"
    out = []
    for i, sense in enumerate(value):
        where = f"senses[{i}]"
        if not isinstance(sense, dict):
            return None, f"{where} must be an object"
        unknown = sorted(set(sense) - set(SENSE_KEYS) - {"labels"})
        if unknown:
            return None, f"{where}: unknown key(s) {unknown}"
        definition = sense.get("definition") or {}
        if not isinstance(definition, dict):
            return None, f"{where}.definition must be an object keyed by language"
        clean_def = {}
        for lang, pill_value in definition.items():
            if not isinstance(lang, str):
                return None, f"{where}.definition: every language key must be a string"
            pills, error = _clean_definition_pills(pill_value, f"{where}.definition.{lang}")
            if error:
                return None, error
            if pills:
                clean_def[lang] = pills
        # An EMPTY definition is accepted *with examples*: the senses
        # migration (SM10) gives a note that had examples but no translations
        # exactly that — one sense holding the examples — and a save must not
        # refuse what the migration itself stored. The operator fills it in
        # the editor. A sense empty of BOTH (no pill in any language after
        # trimming, no examples) is dropped below, silently — a complement or
        # a provider does not keep it alive (stabbur-refurbishing-fixes D8).
        cleaned = {"definition": clean_def}
        complement = sense.get("complement")
        if complement is not None and not isinstance(complement, str):
            return None, f"{where}.complement must be a string"
        if complement and complement.strip():
            cleaned["complement"] = complement.strip()
        examples = sense.get("examples") or []
        if not isinstance(examples, list):
            return None, f"{where}.examples must be a list"
        cleaned["examples"] = []
        for j, ex in enumerate(examples):
            ex, error = _clean_example(ex, f"{where}.examples[{j}]")
            if error:
                return None, error
            cleaned["examples"].append(ex)
        provider = sense.get("provider")
        if provider is not None and not isinstance(provider, str):
            return None, f"{where}.provider must be a string"
        if provider:
            cleaned["provider"] = provider
        if not clean_def and not cleaned["examples"]:
            continue
        out.append(cleaned)
    return out, None


def _clean_unsorted(value):
    if not isinstance(value, list):
        return None, "unsorted_examples must be a list"
    out = []
    for i, ex in enumerate(value):
        ex, error = _clean_example(ex, f"unsorted_examples[{i}]")
        if error:
            return None, error
        out.append(ex)
    return out, None


def _clean_variants(value):
    """notes-additional-features NA5 / D175: `variants` is a list of
    {headword, inflections}. `inflections` is the main field's flat
    {slot: form} object; empty slots are dropped. A block left completely
    blank (no headword, no form) is dropped — an `+ Alternative spelling`
    opened and never filled. A paradigm without a headword is refused,
    since the block would have nothing to name it. The headword is kept as
    written (smia writes `å` on verbs). Returns (cleaned, error)."""
    if not isinstance(value, list):
        return None, "variants must be a list of {headword, inflections}"
    out = []
    for i, item in enumerate(value):
        where = f"variants[{i}]"
        if not isinstance(item, dict):
            return None, f"{where} must be an object {{headword, inflections}}"
        unknown = sorted(set(item) - {"headword", "inflections"})
        if unknown:
            return None, f"{where}: unknown key(s) {unknown}"
        headword = item.get("headword") or ""
        if not isinstance(headword, str):
            return None, f"{where}.headword must be a string"
        inflections = item.get("inflections") or {}
        if not isinstance(inflections, dict):
            return None, f"{where}.inflections must be an object"
        forms = {}
        for slot, form in inflections.items():
            if not isinstance(slot, str) or not isinstance(form, str):
                return None, f"{where}.inflections: every slot and form must be a string"
            if form.strip():
                forms[slot] = form.strip()
        headword = " ".join(headword.split())
        if not headword:
            if forms:
                return None, f"{where} has a paradigm but no headword"
            continue
        out.append({"headword": headword, "inflections": forms})
    return out, None


def _clean_meaning_fields(values: dict) -> str | None:
    """Validates and normalises `senses` / `unsorted_examples` (and, since
    NA5, `variants`) IN PLACE in `values` (a request body or merge form
    state). Returns an error or None."""
    if "variants" in values:
        cleaned, error = _clean_variants(values["variants"])
        if error:
            return error
        values["variants"] = cleaned
    if "senses" in values:
        cleaned, error = _clean_senses(values["senses"])
        if error:
            return error
        values["senses"] = cleaned
    if "unsorted_examples" in values:
        cleaned, error = _clean_unsorted(values["unsorted_examples"])
        if error:
            return error
        values["unsorted_examples"] = cleaned
    return None


def _validate_form_values(values: dict, note: Note, role: str = "survivor") -> str | None:
    """stabbur-merge-fixes tasks 1.2/1.3: submitted form state is held to
    exactly the rules `patch_note` applies, and is validated in full before
    anything is written, so an invalid value can never be partially applied.
    Used for the survivor's values and (stabbur-editor-redesign D10) for an
    absorbed note's values. Returns an error message, or None."""
    error = _retired_field_error(values)
    if error:
        return error
    unknown = [f for f in values if f not in PATCHABLE_FIELDS and f not in ("origin", "import_ref")]
    if unknown:
        return f"cannot set field {unknown[0]!r} on the {role}"

    error = _validate_type_and_status(values, note.type, note.status)
    if error:
        return error

    # The identical value is accepted so a round-trip of the whole note
    # object through the merge request isn't broken by immutability.
    if "origin" in values and values["origin"] != note.origin:
        return "origin is immutable once set"
    if "import_ref" in values and values["import_ref"] != note.import_ref:
        return "import_ref is immutable once set"

    missing = [f for f in REQUIRED_CREATE_FIELDS if f in values and not values[f]]
    if missing:
        return f"missing required fields: {missing}"

    return _clean_meaning_fields(values)


def _apply_form_values(note: Note, values: dict) -> None:
    """Writes submitted form state onto a note. Absent fields mean
    "unchanged" (tasks 1.1), so a client that doesn't send them — an older
    one, or a merge driven from somewhere without an open form — still gets
    the previous behaviour of merging the stored row."""
    for field in PATCHABLE_FIELDS:
        if field in values:
            setattr(note, field, values[field])


def _serialize_similar_match(note: Note, signals: dict) -> dict:
    """similar-notes-merge tasks.md 4.1: a match with its reasons, status,
    origin, and which fields it has to offer — never a bare blended score
    (design D1)."""
    reasons = []
    if "spelling" in signals:
        reasons.append(
            {"signal": "spelling", "label": SIMILAR_NOTES_SIGNAL_LABELS["spelling"], "score": signals["spelling"]}
        )
    if "morphology" in signals:
        reasons.append({"signal": "morphology", "label": SIMILAR_NOTES_SIGNAL_LABELS["morphology"]})
    if "semantic" in signals:
        reasons.append({"signal": "semantic", "label": SIMILAR_NOTES_SIGNAL_LABELS["semantic"]})
    if "variant" in signals:
        reasons.append({"signal": "variant", "label": SIMILAR_NOTES_SIGNAL_LABELS["variant"]})

    return {
        "id": note.id,
        "text": note.text,
        "type": note.type,
        "status": note.status,
        "origin": note.origin,
        "import_ref": note.import_ref,
        "reasons": reasons,
        "has_audio": note.audio_blob is not None,
        "has_transcription": note.transcription is not None,
        "has_inflections": bool(note.inflections),
        "has_senses": bool(note.senses),
        "has_unsorted_examples": bool(note.unsorted_examples),
        "has_translations": bool(note.translations),
        "has_pos": note.pos is not None,
        # stabbur-merge-fixes task 3.1: `headword` (was `lemma`) has a take
        # control, which is shown only when the match actually has one.
        # `text` needs no such flag — every note has a text by construction.
        "has_headword": note.headword is not None and note.headword != "",
        # triage-editor-ux-fixes D4: the actual values, not just presence —
        # reading fields already loaded on `note` to compute the booleans
        # above, not an extra query. The booleans stay too; existing UI
        # logic still branches on them for which take-buttons to render.
        "translations": note.translations or [],
        "senses": note.senses or [],
        "unsorted_examples": note.unsorted_examples or [],
        "inflections": _normalize_inflections(note.inflections),
        "transcription": note.transcription,
        "audio_blob": note.audio_blob,
        "pos": note.pos,
        "headword": note.headword,
        "variants": note.variants or [],
        # stabbur-duplicates: the refill picker filters by the merged-away
        # note's language, which may be this match.
        "source_lang": note.source_lang,
    }


# stabbur-duplicates design D2: what a refill copies from the draft onto the
# ready note it replaces — the WHOLE content, provenance included (origin,
# capture_id, import_ref move with the content, the one sanctioned exception
# to "origin is immutable once set"). Not copied: id, seq, type, status
# (kept), source_lang (kept), created_at.
REFILL_FIELDS = (
    "text",
    "headword",
    "pos",
    "inflections",
    "variants",
    "transcription",
    "audio_blob",
    "audio_sel_ms",
    "translations",
    "senses",
    "unsorted_examples",
    "grammar_rule_id",
    "origin",
    "capture_id",
    "import_ref",
)


def _serialize_identical_match(note: Note, reason: dict) -> dict:
    """stabbur-duplicates tasks 1.2: an identical note with the one reason it
    matched, plus every value the merge sheet's take rows preview (the same
    shape as a similar match, so the UI reads both the same way)."""
    data = _serialize_similar_match(note, {})
    data.pop("reasons", None)
    data["reason"] = reason
    data["source_lang"] = note.source_lang
    data["seq"] = note.seq
    data["audio_sel_ms"] = note.audio_sel_ms
    data["grammar_rule_id"] = note.grammar_rule_id
    data["updated_at"] = _iso(note.updated_at)
    return data


def _identical_sort_key(match: dict):
    # Ready notes first (the one the operator most likely meant), then text.
    return (match["note"].status != "ready", match["note"].text.lower())


def _multi_arg(name: str) -> list[str]:
    """A multi-value query parameter: comma-separated and/or repeated.
    Empty items are dropped; order is kept, duplicates removed."""
    values = []
    for raw in request.args.getlist(name):
        for item in raw.split(","):
            item = item.strip()
            if item and item not in values:
                values.append(item)
    return values


def _validate_type_and_status(body: dict, existing_type: str | None, existing_status: str | None) -> str | None:
    type_ = body.get("type", existing_type)
    status = body.get("status", existing_status)
    if type_ is not None and type_ not in NOTE_TYPES:
        return f"type must be one of {NOTE_TYPES}"
    if status is not None and status not in NOTE_STATUSES:
        return f"status must be one of {NOTE_STATUSES}"
    return None


def _ready_lock_error(values: dict, note: Note) -> str | None:
    """NA6 / D176: a ready note never leaves `ready` and never changes type in
    place — un-marking it would let a DELETE hard-delete it, and a type change
    belongs to /move. Only /replace, /move and a merge `replace` change a
    ready note's identity. Returns an error (the caller answers 409) or None."""
    if note.status != "ready":
        return None
    if "status" in values and values["status"] != "ready":
        return (
            f"note {note.id} is ready; a ready note never goes back to draft — "
            "replace it from a draft instead (POST /api/notes/<id>/replace)"
        )
    if "type" in values and values["type"] != note.type:
        return (
            f"note {note.id} is ready; its type changes only by a move "
            "(POST /api/notes/<id>/move), never in place"
        )
    return None


def _derive_origin(body: dict) -> tuple[str | None, str | None]:
    """design.md D6: explicit `origin` wins; omitted derives `capture` if
    `capture_id` is present, else `manual`. `import` is never derived — an
    `import_ref` with no explicit `origin`, or `origin=import` with no
    `import_ref`, is a 400. Returns (origin, error)."""
    origin = body.get("origin")
    if origin is not None and origin not in NOTE_ORIGINS:
        return None, f"origin must be one of {NOTE_ORIGINS}"

    if origin is None:
        if body.get("import_ref") is not None:
            return None, "import_ref requires an explicit origin=import"
        origin = "capture" if body.get("capture_id") else "manual"

    if origin == "import" and body.get("import_ref") is None:
        return None, "origin=import requires import_ref"

    return origin, None


# notes-additional-features NA3: a saved transcription goes through smia's
# `/ipa/normalize` (the one IPA rule, D151/D174). smia unreachable, slow or
# answering oddly -> the value is saved exactly as typed, and the save still
# succeeds; `scripts/normalize_stored.py --apply` catches it later.
IPA_NORMALIZE_TIMEOUT_SEC = 5.0


def normalize_ipa(value):
    """smia's normalised form of `value`, or `value` itself when smia cannot
    answer. Empty/None values are returned untouched (nothing to normalise)."""
    if not isinstance(value, str) or not value.strip():
        return value
    try:
        status, body = smia_client.post("/ipa/normalize", {"ipa": value}, timeout=IPA_NORMALIZE_TIMEOUT_SEC)
    except smia_client.SmiaUnavailableError:
        return value
    if status == 200 and isinstance(body, dict) and isinstance(body.get("ipa"), str) and body["ipa"].strip():
        return body["ipa"]
    return value


def _normalize_changed_transcription(values: dict, stored: str | None) -> None:
    """IN PLACE: a `transcription` in `values` that differs from the stored
    one is replaced by its normalised form. An unchanged value is left alone
    (and costs no smia call)."""
    if "transcription" in values and values["transcription"] != stored:
        values["transcription"] = normalize_ipa(values["transcription"])


def _replace_from_draft(ready: Note, draft: Note, db, now) -> None:
    """stabbur-duplicates D2, generalised by notes-additional-features NA6 /
    D176 — THE one way a ready note leaves: its content is overwritten with
    the draft's whole content (REFILL_FIELDS, provenance included), it keeps
    its id, seq, type, source_lang and `ready`, and the draft is hard-deleted
    (a draft is never pulled, D44). No tombstone."""
    kept_type, kept_lang = ready.type, ready.source_lang
    values = {field: copy_value(getattr(draft, field)) for field in REFILL_FIELDS}
    db.delete(draft)
    for field, value in values.items():
        setattr(ready, field, value)
    ready.type, ready.source_lang = kept_type, kept_lang
    ready.status = "ready"
    ready.updated_at = now


def _replacement_draft_error(ready: Note, draft: Note | None, draft_id: str):
    """Same-type, same-language, live draft — or (message, status)."""
    if draft is None:
        return f"replacement draft {draft_id} not found", 404
    if draft.id == ready.id:
        return "a note cannot replace itself", 400
    if draft.status != "draft" or draft.deleted_at is not None:
        state = "deleted (a tombstone)" if draft.deleted_at is not None else f"status={draft.status!r}"
        return f"replacement note {draft_id} is {state}; only a draft can replace a ready note", 400
    if draft.type != ready.type:
        return (
            f"replacement draft {draft_id} is a {draft.type!r} note but {ready.id} is a {ready.type!r} note; "
            "a replacement must be the same type",
            400,
        )
    if draft.source_lang != ready.source_lang:
        return (
            f"replacement draft {draft_id} has source_lang={draft.source_lang!r} but {ready.id} has "
            f"{ready.source_lang!r}; a replacement must be the same language",
            400,
        )
    return None


def register_notes_routes(app):
    @app.route("/api/notes", methods=["POST"])
    def create_note():
        body = request.get_json(silent=True)
        if body is None:
            return jsonify({"error": "JSON body required"}), 400

        missing = [f for f in REQUIRED_CREATE_FIELDS if not body.get(f)]
        if missing:
            return jsonify({"error": f"missing required fields: {missing}"}), 400

        error = _validate_type_and_status(body, None, None)
        if error:
            return jsonify({"error": error}), 400

        origin, error = _derive_origin(body)
        if error:
            return jsonify({"error": error}), 400

        error = _retired_field_error(body) or _clean_meaning_fields(body)
        if error:
            return jsonify({"error": error}), 400
        _normalize_changed_transcription(body, None)

        note = Note(
            type=body["type"],
            source_lang=body["source_lang"],
            text=body["text"],
            status=body.get("status", "draft"),
            capture_id=body.get("capture_id"),
            origin=origin,
            import_ref=body.get("import_ref"),
            translations=body.get("translations", []),
            transcription=body.get("transcription"),
            pos=body.get("pos"),
            headword=body.get("headword"),
            inflections=body.get("inflections", {}),
            variants=body.get("variants", []),
            senses=body.get("senses", []),
            unsorted_examples=body.get("unsorted_examples", []),
            audio_blob=body.get("audio_blob"),
            audio_sel_ms=body.get("audio_sel_ms"),
            grammar_rule_id=body.get("grammar_rule_id"),
        )

        with session_scope() as db:
            db.add(note)
            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                return jsonify({"error": _integrity_error_message(exc)}), 400
            return jsonify(_serialize_authoring(note)), 201

    @app.route("/api/notes/<note_id>", methods=["GET"])
    def get_note(note_id):
        with session_scope() as db:
            note = db.get(Note, note_id)
            if note is None:
                return jsonify({"error": "not found"}), 404
            return jsonify(_serialize_authoring(note)), 200

    @app.route("/api/notes/<note_id>", methods=["PATCH"])
    def patch_note(note_id):
        body = request.get_json(silent=True)
        if body is None:
            return jsonify({"error": "JSON body required"}), 400

        with session_scope() as db:
            note = db.get(Note, note_id)
            if note is None:
                return jsonify({"error": "not found"}), 404

            error = _validate_type_and_status(body, note.type, note.status)
            if error:
                return jsonify({"error": error}), 400
            error = _ready_lock_error(body, note)
            if error:
                return jsonify({"error": error}), 409

            # design.md D5: origin/import_ref are immutable — rewriting
            # provenance falsifies a record, it doesn't correct one. The
            # identical value is accepted so a GET -> PATCH round-trip of
            # the full note object isn't broken by this rule.
            if "origin" in body and body["origin"] != note.origin:
                return jsonify({"error": "origin is immutable once set"}), 400
            if "import_ref" in body and body["import_ref"] != note.import_ref:
                return jsonify({"error": "import_ref is immutable once set"}), 400

            error = _retired_field_error(body) or _clean_meaning_fields(body)
            if error:
                return jsonify({"error": error}), 400
            _normalize_changed_transcription(body, note.transcription)

            for field in PATCHABLE_FIELDS:
                if field in body:
                    setattr(note, field, body[field])

            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                return jsonify({"error": _integrity_error_message(exc)}), 400
            return jsonify(_serialize_authoring(note)), 200

    @app.route("/api/notes/<note_id>", methods=["DELETE"])
    def delete_note(note_id):
        with session_scope() as db:
            note = db.get(Note, note_id)
            if note is None:
                return jsonify({"error": "not found"}), 404

            # A draft has never been eligible for the read API to have
            # pulled it — safe to free the id entirely.
            if note.status == "draft":
                db.delete(note)
                return "", 204

            # notes-additional-features NA6 / D176: a ready note may already
            # be a card on the phone, so it is NEVER deleted and no new
            # tombstone is ever created — it leaves only by being replaced
            # from a same-type draft (POST /api/notes/<id>/replace). 409: the
            # request conflicts with the note's state; nothing changes.
            return (
                jsonify(
                    {
                        "error": "a ready note cannot be deleted — replace it with a draft of the same type "
                        f"(POST /api/notes/{note.id}/replace)",
                        "status": note.status,
                    }
                ),
                409,
            )

    @app.route("/api/notes", methods=["GET"])
    def list_notes():
        """`notes-read-api`'s one-directional pull endpoint (D-N4). `status`
        is accepted but has no effect beyond the hard `status=ready` filter
        below — there is no way to ask this endpoint for drafts, regardless
        of what `status=` is set to."""
        source_lang = request.args.get("source_lang")
        since = request.args.get("since")

        stmt = select(Note).where(Note.status == "ready", Note.deleted_at.is_(None))
        if source_lang:
            stmt = stmt.where(Note.source_lang == source_lang)
        if since:
            try:
                since_dt = datetime.datetime.fromisoformat(since.replace("Z", "+00:00"))
            except ValueError:
                return jsonify({"error": "since must be ISO8601"}), 400
            # Filters on updated_at, not created_at, so an edit to an
            # already-ready note is picked up by a later `since` pull too
            # (design.md's Risks/Trade-offs: builder's content-regeneration
            # needs this, not just newly-created notes).
            stmt = stmt.where(Note.updated_at >= since_dt)
        stmt = stmt.order_by(Note.created_at)

        with session_scope() as db:
            notes = db.scalars(stmt).all()
            return jsonify([_serialize_public(n) for n in notes]), 200

    @app.route("/api/notes/authoring", methods=["GET"])
    def list_notes_authoring():
        """D-S1 — the operator-only authoring list: every status, filterable/
        sortable/searchable. A deliberately separate route and query path
        from `list_notes` above (D44's public contract) — never touches that
        function or its `status == "ready"` filter."""
        status = request.args.get("status")
        if status is not None and status not in NOTE_STATUSES:
            return jsonify({"error": f"status must be one of {NOTE_STATUSES}"}), 400

        types = _multi_arg("type")
        if any(t not in NOTE_TYPES for t in types):
            return jsonify({"error": f"type must be one or more of {NOTE_TYPES}"}), 400

        origins = _multi_arg("origin")
        if any(o not in NOTE_ORIGINS for o in origins):
            return jsonify({"error": f"origin must be one or more of {NOTE_ORIGINS}"}), 400

        audio = request.args.get("audio")
        if audio is not None and audio != "any" and audio not in AUDIO_FILTER_STATES:
            return jsonify({"error": f"audio must be one of {['any', *AUDIO_FILTER_STATES]}"}), 400

        missing_fields = _multi_arg("missing")
        if any(m not in MISSING_FILTER_FIELDS for m in missing_fields):
            return jsonify({"error": f"missing must be one or more of {list(MISSING_FILTER_FIELDS)}"}), 400

        updated_within = request.args.get("updated_within")
        if updated_within is not None and updated_within != "any" and updated_within not in UPDATED_WITHIN_WINDOWS:
            return (
                jsonify({"error": f"updated_within must be one of {['any', *UPDATED_WITHIN_WINDOWS]}"}),
                400,
            )

        # note-list-filters NL4/NL5: any of the nine columns in either
        # direction, or "best" — relevance order, meaningful only with a
        # search term (q, below); with no term it falls back to Updated ▼,
        # the same as not having picked a column at all.
        sort = request.args.get("sort", "updated_desc")
        if sort != "best" and sort not in AUTHORING_SORTS:
            return jsonify({"error": f"sort must be one of {sorted({*AUTHORING_SORTS, 'best'})}"}), 400

        stmt = select(Note).where(Note.deleted_at.is_(None))
        if status:
            stmt = stmt.where(Note.status == status)
        if types:
            stmt = stmt.where(Note.type.in_(types))
        if origins:
            stmt = stmt.where(Note.origin.in_(origins))
        # Any part of speech, including a custom one — the classes are the
        # editor's menu, not a constraint on stored data.
        pos_values = _multi_arg("pos")
        if pos_values:
            stmt = stmt.where(Note.pos.in_(pos_values))
        if audio == "has":
            stmt = stmt.where(~_is_missing(Note.audio_blob))
        elif audio == "none":
            stmt = stmt.where(_is_missing(Note.audio_blob))
        for name in missing_fields:
            stmt = stmt.where(_is_missing(getattr(Note, MISSING_FILTER_FIELDS[name])))
        if updated_within and updated_within != "any":
            cutoff = datetime.datetime.now(datetime.timezone.utc) - UPDATED_WITHIN_WINDOWS[updated_within]
            stmt = stmt.where(Note.updated_at >= cutoff)
        grammar_rule_id = request.args.get("grammar_rule_id")
        if grammar_rule_id:
            stmt = stmt.where(Note.grammar_rule_id == grammar_rule_id)
        # stabbur-duplicates: the refill picker lists only drafts in the
        # ready note's language (the merge refuses any other).
        source_lang = request.args.get("source_lang")
        if source_lang:
            stmt = stmt.where(Note.source_lang == source_lang)
        # note-list-filters NL5: values only, never a stored key name (never
        # "definition" purely because a sense has that key), limited to the
        # scope chips (default every scope); ranking for `sort=best` is
        # computed below, once `q` is known.
        q = (request.args.get("q") or "").strip()
        scopes = _multi_arg("scope") or list(SEARCH_SCOPES)
        bad_scopes = [s for s in scopes if s not in SEARCH_SCOPES]
        if bad_scopes:
            return jsonify({"error": f"scope must be one or more of {list(SEARCH_SCOPES)}"}), 400
        if q:
            pattern = _regex_escape(q)
            like = f"%{_like_escape(q)}%"
            stmt = stmt.where(or_(*(_search_scope_predicate(s, pattern, like) for s in scopes)))

        # note-list-filters NL2: Created and Updated are inclusive date
        # ranges (from, to, or both) — the quick chips (Today/7 days/30
        # days) are a client-side concern that resolves to `from` before
        # the request is sent, so this endpoint only ever sees plain dates.
        try:
            created_from = _parse_date_bound(request.args["created_from"], "created_from") if request.args.get("created_from") else None
            created_to = _parse_date_bound(request.args["created_to"], "created_to") if request.args.get("created_to") else None
            updated_from = _parse_date_bound(request.args["updated_from"], "updated_from") if request.args.get("updated_from") else None
            updated_to = _parse_date_bound(request.args["updated_to"], "updated_to") if request.args.get("updated_to") else None
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        for clause in (*_date_range_clauses(Note.created_at, created_from, created_to), *_date_range_clauses(Note.updated_at, updated_from, updated_to)):
            stmt = stmt.where(clause)

        # stabbur-triage-queues task 1.1: two dimensions added beyond the
        # operator's list, both free from columns that already exist.
        source_lang = request.args.get("source_lang")
        if source_lang:
            stmt = stmt.where(Note.source_lang == source_lang)

        updated_since = request.args.get("updated_since")
        if updated_since:
            window = UPDATED_SINCE_WINDOWS.get(updated_since)
            if window is None:
                return (
                    jsonify({"error": f"updated_since must be one of {sorted(UPDATED_SINCE_WINDOWS)}"}),
                    400,
                )
            cutoff = datetime.datetime.now(datetime.timezone.utc) - window
            stmt = stmt.where(Note.updated_at >= cutoff)

        # task 1.2/1.3: three-state field presence. An unknown state is a
        # 400, never silently ignored — a queue that quietly stopped
        # filtering would look like a queue with different contents.
        for field in (*FIELD_PRESENCE_FILTERS, *FIELD_PRESENCE_ALIASES):
            state = request.args.get(f"{field}_presence")
            if state is None or state == "any":
                continue
            if state not in FIELD_PRESENCE_STATES:
                return (
                    jsonify({"error": f"{field}_presence must be one of {list(FIELD_PRESENCE_STATES)}"}),
                    400,
                )
            column = getattr(Note, FIELD_PRESENCE_ALIASES.get(field, field))
            predicate = _is_missing(column)
            stmt = stmt.where(predicate if state == "missing" else ~predicate)

        # Paging (task 2.1). Bounded, and a bad value is a 400 rather than a
        # silent clamp — a clamped page size makes the pager's own arithmetic
        # lie about which slice is on screen.
        try:
            limit = int(request.args.get("limit", DEFAULT_PAGE_LIMIT))
            offset = int(request.args.get("offset", 0))
        except ValueError:
            return jsonify({"error": "limit and offset must be integers"}), 400
        if limit < 1 or limit > MAX_PAGE_LIMIT:
            return jsonify({"error": f"limit must be between 1 and {MAX_PAGE_LIMIT}"}), 400
        if offset < 0:
            return jsonify({"error": "offset must not be negative"}), 400

        if sort == "best" and q:
            # NL5: exact text, then starts-with, then the rest; each tier
            # shorter text first, then A-Z. Scoped by the Text chip only —
            # ranking is about the headline match, not every scope.
            needle = q.lower()
            if "text" in scopes:
                rank_expr = case(
                    (func.lower(Note.text) == needle, 0),
                    (func.lower(Note.text).like(f"{_like_escape(needle)}%", escape="\\"), 1),
                    else_=2,
                )
            else:
                rank_expr = literal(3)
            order = (rank_expr.asc(), func.length(Note.text).asc(), Note.text.asc())
        else:
            order = AUTHORING_SORTS[sort if sort != "best" else "updated_desc"]
            order = order if isinstance(order, tuple) else (order,)
        stmt = stmt.order_by(*order)

        with session_scope() as db:
            # The total counts the FILTERS, not the page (task 2.2) — it is
            # what the pager divides into pages, so it is computed from the
            # same statement with its ordering and window removed.
            counted = stmt.order_by(None).subquery()
            total = db.scalar(select(func.count()).select_from(counted))
            # The summary line's breakdown must describe the FILTERED set,
            # not the page — deriving it from the page (as the unpaged list
            # did from the whole array) would quietly turn "69 missing audio"
            # into "however many of these 20 are missing audio".
            ready = db.scalar(
                select(func.count()).select_from(counted).where(counted.c.status == "ready")
            )
            # The SAME predicate the `audio_blob_presence=missing` filter
            # uses — NULL *or* empty. Counting only NULL here would let a
            # note sit in the queue without being in the number that sent
            # the operator to it.
            missing_audio = db.scalar(
                select(func.count()).select_from(counted).where(_is_missing(counted.c.audio_blob))
            )
            page = db.scalars(stmt.limit(limit).offset(offset)).all()
            rows = [_serialize_authoring(note) for note in page]
            return (
                jsonify(
                    {
                        "notes": rows,
                        "total": total,
                        "limit": limit,
                        "offset": offset,
                        "counts": {
                            "ready": ready,
                            "draft": total - ready,
                            "missing_audio": missing_audio,
                        },
                    }
                ),
                200,
            )

    @app.route("/api/notes/authoring/counts", methods=["GET"])
    def notes_authoring_counts():
        """note-triage: a remaining count per origin for the queue selector
        (design.md tasks 1.3), so switching queues doesn't require fetching
        every origin's full note list just to show a count."""
        status = request.args.get("status", "draft")
        if status not in NOTE_STATUSES:
            return jsonify({"error": f"status must be one of {NOTE_STATUSES}"}), 400

        with session_scope() as db:
            rows = db.execute(
                select(Note.origin, func.count())
                .where(Note.status == status, Note.deleted_at.is_(None))
                .group_by(Note.origin)
            ).all()
            counts = dict.fromkeys(NOTE_ORIGINS, 0)
            counts.update(dict(rows))
            return jsonify(counts), 200

    @app.route("/api/grammar_rules", methods=["POST"])
    def create_grammar_rule():
        # Minimal support so the authoring UI can create a grammar_rule row
        # for `type=grammar` notes to reference (03-data-model.md), without
        # building any of P8's triage machinery around it.
        body = request.get_json(silent=True)
        if body is None or not body.get("title") or not body.get("html"):
            return jsonify({"error": "title and html are required"}), 400
        rule = GrammarRule(title=body["title"], html=body["html"])
        with session_scope() as db:
            db.add(rule)
            db.flush()
            return jsonify(_serialize_grammar_rule(rule, 0)), 201

    @app.route("/api/grammar_rules", methods=["GET"])
    def list_grammar_rules():
        sort = request.args.get("sort", "usage_desc")
        grammar_sorts = ("usage_desc", "usage_asc", "title_asc", "title_desc")
        if sort not in grammar_sorts:
            return jsonify({"error": f"sort must be one of {list(grammar_sorts)}"}), 400
        q = request.args.get("q")

        with session_scope() as db:
            stmt = select(GrammarRule)
            if q:
                stmt = stmt.where(GrammarRule.title.ilike(f"%{q}%"))
            rules = db.scalars(stmt).all()
            counts = _grammar_rule_usage_counts(db, [r.id for r in rules])
            rows = [_serialize_grammar_rule(r, counts.get(r.id, 0)) for r in rules]
            if sort == "usage_desc":
                rows.sort(key=lambda r: r["usage_count"], reverse=True)
            elif sort == "usage_asc":
                rows.sort(key=lambda r: r["usage_count"])
            elif sort == "title_desc":
                rows.sort(key=lambda r: r["title"].lower(), reverse=True)
            else:
                rows.sort(key=lambda r: r["title"].lower())
            return jsonify(rows), 200

    @app.route("/api/grammar_rules/<int:rule_id>", methods=["GET"])
    def get_grammar_rule(rule_id):
        with session_scope() as db:
            rule = db.get(GrammarRule, rule_id)
            if rule is None:
                return jsonify({"error": "not found"}), 404
            counts = _grammar_rule_usage_counts(db, [rule_id])
            return jsonify(_serialize_grammar_rule(rule, counts.get(rule_id, 0))), 200

    @app.route("/api/grammar_rules/<int:rule_id>", methods=["PATCH"])
    def patch_grammar_rule(rule_id):
        body = request.get_json(silent=True)
        if body is None:
            return jsonify({"error": "JSON body required"}), 400

        with session_scope() as db:
            rule = db.get(GrammarRule, rule_id)
            if rule is None:
                return jsonify({"error": "not found"}), 404

            for field in ("title", "html"):
                if field in body:
                    setattr(rule, field, body[field])

            db.flush()
            counts = _grammar_rule_usage_counts(db, [rule_id])
            return jsonify(_serialize_grammar_rule(rule, counts.get(rule_id, 0))), 200

    @app.route("/api/grammar_rules/<int:rule_id>", methods=["DELETE"])
    def delete_grammar_rule(rule_id):
        # D-S3/D-S4's race note: check-then-delete inside the same
        # transaction/session, not two separate round-trips, so a note
        # created with this rule's id between the check and the delete
        # can't slip through.
        with session_scope() as db:
            rule = db.get(GrammarRule, rule_id)
            if rule is None:
                return jsonify({"error": "not found"}), 404

            count = db.scalar(
                select(func.count()).select_from(Note).where(Note.grammar_rule_id == rule_id)
            )
            if count:
                return (
                    jsonify({"error": f"grammar rule is referenced by {count} note(s)", "reference_count": count}),
                    409,
                )

            db.delete(rule)
            return "", 204

    @app.route("/api/notes/<note_id>/similar", methods=["GET"])
    def similar_notes(note_id):
        """similar-notes-merge tasks.md 4.1."""
        with session_scope() as db:
            note = db.get(Note, note_id)
            if note is None:
                return jsonify({"error": "not found"}), 404

            matches = similarity.find_similar(db, note)
            matches.sort(key=lambda m: m["note"].text.lower())
            return jsonify([_serialize_similar_match(m["note"], m["signals"]) for m in matches]), 200

    # --------------------------------------------------------- identical --
    # stabbur-duplicates design D1/D4. The editor banner asks for one note's
    # identical set: by id (GET) or — for an unsaved form, and on every edit
    # of text/type/inflections — by the typed values (POST, optionally with
    # `id` to exclude the note itself). The Duplicates page asks for every
    # group at once. All three run the one normalisation in similarity.py.
    @app.route("/api/notes/<note_id>/identical", methods=["GET"])
    def identical_notes(note_id):
        with session_scope() as db:
            note = db.get(Note, note_id)
            if note is None:
                return jsonify({"error": "not found"}), 404
            matches = similarity.find_identical(
                db,
                text=note.text,
                type_=note.type,
                source_lang=note.source_lang,
                inflections=note.inflections,
                exclude_id=note.id,
            )
            matches.sort(key=_identical_sort_key)
            return jsonify([_serialize_identical_match(m["note"], m["reason"]) for m in matches]), 200

    @app.route("/api/notes/identical", methods=["POST"])
    def identical_notes_for_values():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": "JSON body required"}), 400
        text = body.get("text") or ""
        type_ = body.get("type") or "word"
        source_lang = body.get("source_lang") or "no"
        inflections = body.get("inflections") or {}
        if not isinstance(text, str) or type_ not in NOTE_TYPES or not isinstance(inflections, dict):
            return jsonify({"error": "text must be a string, type one of the note types, inflections an object"}), 400
        with session_scope() as db:
            matches = similarity.find_identical(
                db,
                text=text,
                type_=type_,
                source_lang=source_lang,
                inflections=inflections,
                exclude_id=body.get("id"),
            )
            matches.sort(key=_identical_sort_key)
            return jsonify([_serialize_identical_match(m["note"], m["reason"]) for m in matches]), 200

    @app.route("/api/notes/identity_keys", methods=["GET"])
    def note_identity_keys():
        """stabbur-senses-model SM35/SM39: every live word and expression
        note's identity key (the same `similarity.identity_key` the
        identical check uses), so the Related drawer can mark an expression
        that is already a note with ✓ and the create popup can show the
        identical banner as its text is edited, without a request per row
        or per keystroke."""
        source_lang = request.args.get("source_lang") or "no"
        with session_scope() as db:
            rows = db.execute(
                select(Note.id, Note.text, Note.type, Note.status).where(
                    Note.deleted_at.is_(None),
                    Note.source_lang == source_lang,
                    Note.type.in_(("word", "expression")),
                )
            ).all()
            out = []
            for note_id, text, type_, status in rows:
                key = similarity.identity_key(text)
                if key:
                    out.append({"id": note_id, "text": text, "type": type_, "status": status, "key": key})
            return jsonify(out), 200

    @app.route("/api/notes/duplicates", methods=["GET"])
    def duplicate_groups():
        """stabbur-duplicates tasks 1.3: every group of identical notes,
        groups holding 2+ ready notes first (then by key). No dismissal
        exists — a group leaves this list only when its identity does."""
        with session_scope() as db:
            groups = similarity.identical_groups(db)
            out = []
            for g in groups:
                notes = sorted(g["notes"], key=lambda n: (n.status != "ready", n.text.lower()))
                ready = sum(1 for n in notes if n.status == "ready")
                out.append(
                    {
                        "key": g["key"],
                        "type": g["type"],
                        "source_lang": g["source_lang"],
                        "note_count": len(notes),
                        "ready_count": ready,
                        "notes": [_serialize_identical_match(n, None) for n in notes],
                    }
                )
            out.sort(key=lambda g: (g["ready_count"] < 2, g["key"], g["type"]))
            return (
                jsonify(
                    {
                        "groups": out,
                        "group_count": len(out),
                        "ready_group_count": sum(1 for g in out if g["ready_count"] >= 2),
                    }
                ),
                200,
            )

    # ------------------------------------------------------------- merge --
    # HOW THE EDITOR CALLS THIS (stabbur-editor-redesign D10). The merge is
    # two-way in the UI but ONE shape here: a survivor absorbs drafts.
    #
    # "Into this note" — the open note survives:
    #     {survivor_id: <open>, absorbed_ids: [<other>],
    #      take: {<field>: <other>, ...},
    #      survivor_values: <the open form's fields>}
    #
    # "This note into '<other>'" — the open note is absorbed:
    #     {survivor_id: <other>, absorbed_ids: [<open>],
    #      take: {<field>: <open>, ...},
    #      absorbed_values: {<open>: <the open form's fields>}}
    #   `survivor_values` is omitted (the survivor is not being edited); the
    #   open form's unsaved edits travel as `absorbed_values`, which are
    #   applied to the absorbed note before the takes read from it, so what
    #   is taken is what the operator sees, exactly as save-then-merge
    #   (stabbur-merge-fixes D1) guarantees for the survivor side. The open
    #   note must be a draft — stored AND as submitted — or the request is
    #   refused (the UI disables this direction for a ready note).
    #
    # `take` keys: headword, pos, audio_blob, audio_sel_ms, transcription (all
    # REPLACE), text and inflections (JOIN "kept / taken", inflections slot
    # by slot — stabbur-small-fixes D2), translations, senses,
    # unsorted_examples (all ADD with de-duplication). Taking `inflections` also brings the source's pos.
    #
    # stabbur-duplicates D2 — a READY note may be merged away only by
    # REFILLING it: `refill: {<ready absorbed id>: <draft id>}`. The takes
    # read the ready note's values first; then the ready note gets the whole
    # content of the draft (REFILL_FIELDS) and keeps its id, seq, type and
    # `ready`; the draft is hard-deleted. No ready note is ever deleted.
    #
    # The response is the survivor (authoring shape) plus `absorbed_ids`
    # (as requested), `deleted_ids` (rows actually deleted: absorbed drafts
    # and refill drafts) and `refilled` ({ready id: draft id}).
    @app.route("/api/notes/merge", methods=["POST"])
    def merge_notes():
        """similar-notes-merge tasks.md 4.2-4.7: one survivor absorbs one or
        more notes, taking the given per-field selections. Enforced here,
        not only in the UI (design D3): every absorbed note must be a
        `draft` — that is the single rule the four status combinations
        (tasks.md 6.5) reduce to, since the survivor's own status is
        unconstrained.

        stabbur-merge-fixes: the request also carries `survivor_values`, the
        open form's current state, which is saved onto the survivor *before*
        the takes are applied, inside this same transaction — so a merge can
        never silently discard an edit the operator had not saved.
        stabbur-editor-redesign D10 adds `absorbed_values` for the reverse
        direction (see the block comment above)."""
        body = request.get_json(silent=True)
        if body is None:
            return jsonify({"error": "JSON body required"}), 400

        survivor_id = body.get("survivor_id")
        absorbed_ids = body.get("absorbed_ids") or []
        take = body.get("take") or {}
        # stabbur-merge-fixes D1: the survivor's *currently edited* values,
        # not the stored row. Omitted entirely by an older client, which
        # then keeps working exactly as before.
        survivor_values = body.get("survivor_values")
        if survivor_values is not None and not isinstance(survivor_values, dict):
            return jsonify({"error": "survivor_values must be an object"}), 400
        absorbed_values = body.get("absorbed_values") or {}
        if not isinstance(absorbed_values, dict) or not all(isinstance(v, dict) for v in absorbed_values.values()):
            return jsonify({"error": "absorbed_values must be an object of objects keyed by absorbed id"}), 400

        # NA6 / D176: "refill" is now called "replace"; both keys are read
        # (`replace` wins), so an older client keeps working.
        refill = body.get("replace") or body.get("refill") or {}
        if not isinstance(refill, dict) or not all(isinstance(v, str) and v for v in refill.values()):
            return jsonify({"error": "refill must be an object mapping a ready absorbed id to a draft id"}), 400

        if not survivor_id or not absorbed_ids:
            return jsonify({"error": "survivor_id and absorbed_ids are required"}), 400
        if survivor_id in absorbed_ids:
            return jsonify({"error": "a note cannot absorb itself"}), 400
        stray_refill = [i for i in refill if i not in absorbed_ids]
        if stray_refill:
            return jsonify({"error": f"refill given for {stray_refill[0]}, which is not absorbed"}), 400
        refill_ids = list(refill.values())
        if len(set(refill_ids)) != len(refill_ids):
            return jsonify({"error": "one draft cannot refill two notes"}), 400
        clash = [d for d in refill_ids if d == survivor_id or d in absorbed_ids]
        if clash:
            return jsonify({"error": f"refill draft {clash[0]} is already part of this merge"}), 400
        stray = [i for i in absorbed_values if i not in absorbed_ids]
        if stray:
            return jsonify({"error": f"absorbed_values given for {stray[0]}, which is not absorbed"}), 400
        for field in take:
            if field not in MERGE_TAKE_FIELDS:
                return jsonify({"error": f"cannot take field {field!r}"}), 400

        with session_scope() as db:
            survivor = db.get(Note, survivor_id)
            if survivor is None:
                return jsonify({"error": "survivor not found"}), 404

            absorbed_notes = []
            for absorbed_id in absorbed_ids:
                # Row-locked for the rest of the transaction: a concurrent
                # save or merge must not change a row this merge deletes or
                # refills between the checks below and the writes.
                absorbed = db.get(Note, absorbed_id, with_for_update=True)
                if absorbed is None:
                    return jsonify({"error": f"absorbed note {absorbed_id} not found"}), 404
                submitted_status = absorbed_values.get(absorbed_id, {}).get("status", absorbed.status)
                if absorbed.status == "ready" and absorbed.deleted_at is None:
                    # stabbur-duplicates D2: never deleted — merged away only
                    # by refilling it from a same-type draft.
                    if absorbed_id not in refill:
                        return (
                            jsonify(
                                {
                                    "error": f"absorbed note {absorbed_id} is ready; only draft notes can be deleted "
                                    "by a merge — name a draft of the same type in `refill` to refill it instead"
                                }
                            ),
                            400,
                        )
                    absorbed_notes.append(absorbed)
                    continue
                if absorbed_id in refill:
                    state = "deleted (a tombstone)" if absorbed.deleted_at is not None else f"status={absorbed.status!r}"
                    return (
                        jsonify({"error": f"absorbed note {absorbed_id} is {state}; only a live ready note is refilled"}),
                        400,
                    )
                if absorbed.status != "draft" or submitted_status != "draft":
                    status = absorbed.status if absorbed.status != "draft" else submitted_status
                    return (
                        jsonify(
                            {
                                "error": f"absorbed note {absorbed_id} has status={status!r}; "
                                "only draft notes can be absorbed by a merge"
                            }
                        ),
                        400,
                    )
                absorbed_notes.append(absorbed)
            absorbed_by_id = {n.id: n for n in absorbed_notes}

            refill_drafts = {}
            for ready_id, draft_id in refill.items():
                draft = db.get(Note, draft_id, with_for_update=True)
                if draft is None:
                    return jsonify({"error": f"refill draft {draft_id} not found"}), 404
                if draft.status != "draft" or draft.deleted_at is not None:
                    state = "deleted (a tombstone)" if draft.deleted_at is not None else f"status={draft.status!r}"
                    return jsonify({"error": f"refill note {draft_id} is {state}; only a draft can refill"}), 400
                if draft.type != absorbed_by_id[ready_id].type:
                    return (
                        jsonify(
                            {
                                "error": f"refill draft {draft_id} is a {draft.type!r} note but "
                                f"{ready_id} is a {absorbed_by_id[ready_id].type!r} note; a refill must be the same type"
                            }
                        ),
                        400,
                    )
                if draft.source_lang != absorbed_by_id[ready_id].source_lang:
                    return (
                        jsonify(
                            {
                                "error": f"refill draft {draft_id} has source_lang={draft.source_lang!r} but "
                                f"{ready_id} has {absorbed_by_id[ready_id].source_lang!r}; a refill must be the same language"
                            }
                        ),
                        400,
                    )
                refill_drafts[ready_id] = draft
            # The stored type/source_lang, read before any submitted form
            # values touch the row: the refilled note keeps them.
            kept_identity = {i: (absorbed_by_id[i].type, absorbed_by_id[i].source_lang) for i in refill_drafts}

            # Every take's source is resolved before a single value is
            # written: an unknown source has to be refused without having
            # already applied the takes that happened to be iterated first
            # (session_scope commits on return, so an early return out of a
            # half-applied loop would persist it).
            resolved_takes = []
            for field, source_id in take.items():
                source = survivor if source_id == survivor.id else absorbed_by_id.get(source_id)
                if source is None:
                    return jsonify({"error": f"take source {source_id} is not part of this merge"}), 400
                resolved_takes.append((field, source))
            # An explicitly staged `pos` take is applied last, so it wins
            # over the one an `inflections` take drags along below rather
            # than depending on dict order.
            resolved_takes.sort(key=lambda pair: pair[0] == "pos")

            if survivor_values is not None:
                error = _validate_form_values(survivor_values, survivor)
                if error:
                    return jsonify({"error": error}), 400
                error = _ready_lock_error(survivor_values, survivor)
                if error:
                    return jsonify({"error": error}), 409
                _normalize_changed_transcription(survivor_values, survivor.transcription)
            for absorbed_id, values in absorbed_values.items():
                error = _validate_form_values(values, absorbed_by_id[absorbed_id], role="absorbed note")
                if error:
                    return jsonify({"error": error}), 400

            # Ordering is load-bearing (design D1): the forms' values first,
            # the takes on top. A take is the operator saying "and also bring
            # this across", which must win over whatever the form held — and
            # for the two additive fields it is also what makes the result
            # correct, since the taken value then appends to the *edited*
            # value rather than to the stored one. An absorbed note's values
            # are applied for the same reason: the take reads what is shown.
            if survivor_values is not None:
                _apply_form_values(survivor, survivor_values)
            for absorbed_id, values in absorbed_values.items():
                _apply_form_values(absorbed_by_id[absorbed_id], values)

            for field, source in resolved_takes:
                value = getattr(source, field)
                if field == "inflections":
                    # A source note saved before the prefix-stripping fix (or
                    # one whose inflections were never re-edited since) can
                    # still carry the grammatical-marker prefix on its stored
                    # values — stripped here too, so a merge never reintroduces
                    # it onto the survivor.
                    value = _normalize_inflections(value)
                    if source is not survivor:
                        value = _join_inflections(survivor.inflections, value)
                elif field == "text" and source is not survivor:
                    value = _join_take_value(survivor.text, value)
                elif field in MERGE_ADDITIVE_FIELDS and source is not survivor:
                    if field == "translations":
                        value = _merge_translation_lists(survivor.translations, value)
                    elif field == "senses":
                        value = _merge_sense_lists(survivor.senses, value)
                    else:
                        value = _merge_example_lists(survivor.unsorted_examples, value)
                setattr(survivor, field, value)
                if field == "inflections" and source is not survivor and source.pos is not None:
                    # D2: the paradigm's part of speech comes with it, always
                    # — INFLECTION_SHAPES is keyed by pos, so a paradigm
                    # landing on a note with a different pos renders into
                    # fields that do not exist and the take looks like it did
                    # nothing. Unconditional, and server-side, so the client
                    # has no pairing bookkeeping of its own to get wrong.
                    # A source with no pos of its own is the one exception:
                    # there is nothing to carry, and clearing the survivor's
                    # pos would leave the paradigm just taken with no shape
                    # to render into at all — the opposite of the point.
                    # (A `pos` take on its own is the reverse: it replaces the
                    # part of speech and never touches inflections.)
                    survivor.pos = source.pos

            # Hard-deleted, never tombstoned — every absorbed note not being
            # refilled was just asserted to be a draft above, and a draft has
            # never been eligible for the read API to have pulled it (design
            # D3). Values applied to it above are discarded with it; they
            # existed only so its takes read the operator's unsaved edits.
            now = datetime.datetime.now(datetime.timezone.utc)
            deleted_ids = []
            for absorbed in absorbed_notes:
                if absorbed.id in refill_drafts:
                    continue
                db.delete(absorbed)
                deleted_ids.append(absorbed.id)

            # stabbur-duplicates D2: AFTER the takes, which therefore read the
            # ready note's own (pre-refill) values. The ready note keeps id,
            # seq, type, source_lang and is ready whatever the form said; the
            # draft's whole content — provenance included — replaces the rest,
            # and the draft is hard-deleted (a draft is never pulled, D44).
            for ready_id, draft in refill_drafts.items():
                ready = absorbed_by_id[ready_id]
                values = {field: copy_value(getattr(draft, field)) for field in REFILL_FIELDS}
                db.delete(draft)
                deleted_ids.append(draft.id)
                for field, value in values.items():
                    setattr(ready, field, value)
                ready.type, ready.source_lang = kept_identity[ready_id]
                ready.status = "ready"
                ready.updated_at = now

            # D82: bumped explicitly so a merge that takes zero fields (pure
            # duplicate absorption) still counts as a change the builder's
            # `since` pull sees — onupdate=func.now() only fires when a
            # column is actually assigned.
            survivor.updated_at = now

            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                return jsonify({"error": _integrity_error_message(exc)}), 400

            result = _serialize_authoring(survivor)
            result["absorbed_ids"] = list(absorbed_ids)
            result["deleted_ids"] = deleted_ids
            result["refilled"] = {ready_id: draft.id for ready_id, draft in refill_drafts.items()}
            result["replaced"] = result["refilled"]
            return jsonify(result), 200

    # ----------------------------------------------------------- replace --
    # notes-additional-features NA6 / D176: Delete on a ready note. The ready
    # note's content is overwritten from a same-type, same-language draft
    # (keeping id, seq, type, `ready`), and the draft is hard-deleted — one
    # transaction. Body: {draft_id}. Response: the replaced note (authoring
    # shape) plus `deleted_ids: [draft_id]`.
    @app.route("/api/notes/<note_id>/replace", methods=["POST"])
    def replace_note(note_id):
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("draft_id"), str) or not body["draft_id"]:
            return jsonify({"error": "draft_id is required"}), 400
        draft_id = body["draft_id"]
        with session_scope() as db:
            ready = db.get(Note, note_id, with_for_update=True)
            if ready is None:
                return jsonify({"error": "not found"}), 404
            if ready.status != "ready" or ready.deleted_at is not None:
                state = "deleted (a tombstone)" if ready.deleted_at is not None else f"status={ready.status!r}"
                return jsonify({"error": f"note {note_id} is {state}; only a live ready note is replaced — delete a draft instead"}), 400
            draft = db.get(Note, draft_id, with_for_update=True)
            problem = _replacement_draft_error(ready, draft, draft_id)
            if problem:
                return jsonify({"error": problem[0]}), problem[1]
            _replace_from_draft(ready, draft, db, datetime.datetime.now(datetime.timezone.utc))
            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                return jsonify({"error": _integrity_error_message(exc)}), 400
            result = _serialize_authoring(ready)
            result["deleted_ids"] = [draft_id]
            return jsonify(result), 200

    # -------------------------------------------------------------- move --
    # notes-additional-features NA6 / D176: a ready note's type change. One
    # transaction: a new DRAFT of `type` gets the ready note's current
    # content — its stored row with `values` (the open form, unsaved edits
    # included) on top, provenance moving with the content — then the ready
    # note is replaced from `draft_id` (same rules as /replace) and that
    # draft is deleted. Body: {type?, draft_id, values?} — `type` omitted or
    # equal to the note's own is Back to draft (stabbur-refurbishing-fixes). Response: {moved:
    # <new draft>, replaced: <the ready note>, deleted_ids: [draft_id]}.
    @app.route("/api/notes/<note_id>/move", methods=["POST"])
    def move_note(note_id):
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": "JSON body required"}), 400
        # stabbur-refurbishing-fixes D5: `type` is optional, and a type equal
        # to the note's own is accepted — the same transaction with no type
        # change is "Back to draft" (the ready note's content leaves as a new
        # draft, the ready id is filled from the picked draft). D176 is
        # untouched: the ready note is never `draft` at any point.
        new_type = body.get("type")
        draft_id = body.get("draft_id")
        values = body.get("values") or {}
        if new_type is not None and new_type not in NOTE_TYPES:
            return jsonify({"error": f"type must be one of {NOTE_TYPES}"}), 400
        if not isinstance(draft_id, str) or not draft_id:
            return jsonify({"error": "draft_id is required"}), 400
        if not isinstance(values, dict):
            return jsonify({"error": "values must be an object"}), 400
        values = {k: v for k, v in values.items() if k not in ("type", "status")}
        with session_scope() as db:
            ready = db.get(Note, note_id, with_for_update=True)
            if ready is None:
                return jsonify({"error": "not found"}), 404
            if ready.status != "ready" or ready.deleted_at is not None:
                state = "deleted (a tombstone)" if ready.deleted_at is not None else f"status={ready.status!r}"
                return jsonify({"error": f"note {note_id} is {state}; only a live ready note is moved — a draft changes type in place"}), 400
            if new_type is None:
                new_type = ready.type
            draft = db.get(Note, draft_id, with_for_update=True)
            problem = _replacement_draft_error(ready, draft, draft_id)
            if problem:
                return jsonify({"error": problem[0]}), problem[1]
            if values.get("source_lang", ready.source_lang) != ready.source_lang:
                return (
                    jsonify(
                        {
                            "error": f"values have source_lang={values['source_lang']!r} but {note_id} has "
                            f"{ready.source_lang!r}; a move keeps the language"
                        }
                    ),
                    400,
                )
            # Validated as the note it becomes: a draft of `new_type`.
            values = dict(values, type=new_type, status="draft")
            error = _validate_form_values(values, ready)
            if error:
                return jsonify({"error": error}), 400
            values = {k: v for k, v in values.items() if k not in ("type", "status")}
            _normalize_changed_transcription(values, ready.transcription)

            content = {field: copy_value(getattr(ready, field)) for field in DUPLICATED_FIELDS}
            content.update({k: copy_value(v) for k, v in values.items() if k in DUPLICATED_FIELDS})
            content["type"] = new_type
            moved = Note(
                status="draft",
                origin=ready.origin,
                capture_id=ready.capture_id,
                import_ref=copy_value(ready.import_ref),
                **content,
            )
            _replace_from_draft(ready, draft, db, datetime.datetime.now(datetime.timezone.utc))
            db.add(moved)
            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                return jsonify({"error": _integrity_error_message(exc)}), 400
            return (
                jsonify(
                    {
                        "moved": _serialize_authoring(moved),
                        "replaced": _serialize_authoring(ready),
                        "deleted_ids": [draft_id],
                    }
                ),
                200,
            )

    # --------------------------------------------------------- duplicate --
    # stabbur-editor-redesign D11. A new draft with every authored field
    # copied (audio included: blobs are content-addressed, so the bytes are
    # shared, not copied). Provenance is NOT copied — a capture backs exactly
    # one note and an import ref names one imported note — so the copy is
    # origin=manual with no capture_id and no import_ref. The response is the
    # new note (authoring shape) plus `duplicated_from: <original id>`, which
    # is not stored; the UI uses it to label the copy.
    @app.route("/api/notes/<note_id>/duplicate", methods=["POST"])
    def duplicate_note(note_id):
        with session_scope() as db:
            original = db.get(Note, note_id)
            # A tombstoned note has left every list; copying it would bring
            # deleted content back under a new id.
            if original is None or original.deleted_at is not None:
                return jsonify({"error": "not found"}), 404
            duplicate = Note(
                status="draft",
                origin="manual",
                capture_id=None,
                import_ref=None,
                **{field: copy_value(getattr(original, field)) for field in DUPLICATED_FIELDS},
            )
            db.add(duplicate)
            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                return jsonify({"error": _integrity_error_message(exc)}), 400
            result = _serialize_authoring(duplicate)
            result["duplicated_from"] = original.id
            return jsonify(result), 201


def _serialize_grammar_rule(rule: GrammarRule, usage_count: int) -> dict:
    return {"id": rule.id, "title": rule.title, "html": rule.html, "usage_count": usage_count}


def _grammar_rule_usage_counts(db, rule_ids: list[int]) -> dict[int, int]:
    if not rule_ids:
        return {}
    rows = db.execute(
        select(Note.grammar_rule_id, func.count())
        .where(Note.grammar_rule_id.in_(rule_ids), Note.deleted_at.is_(None))
        .group_by(Note.grammar_rule_id)
    ).all()
    return {rule_id: count for rule_id, count in rows}


def _integrity_error_message(exc: IntegrityError) -> str:
    if "ck_notes_grammar_requires_rule" in str(exc.orig):
        return "type=grammar notes require grammar_rule_id"
    if "ck_notes_type" in str(exc.orig):
        return f"type must be one of {NOTE_TYPES}"
    if "ck_notes_status" in str(exc.orig):
        return f"status must be one of {NOTE_STATUSES}"
    if "ck_notes_origin" in str(exc.orig):
        return f"origin must be one of {NOTE_ORIGINS}"
    if "ck_notes_capture_origin_requires_capture_id" in str(exc.orig):
        return "origin=capture requires capture_id"
    if "ck_notes_import_origin_requires_import_ref" in str(exc.orig):
        return "origin=import requires import_ref"
    if "ck_notes_manual_origin_has_no_provenance" in str(exc.orig):
        return "origin=manual requires both capture_id and import_ref to be null"
    if "ck_captures_source_shape" in str(exc.orig):
        return "source must contain a recognised shape (web or youtube)"
    return "invalid note data"
