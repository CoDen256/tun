"""
db/models.py — SQLAlchemy ORM models for stabbur's own Postgres database.

D42/D43: no cross-service foreign keys — this schema never references
mjolnir/hub's tables, and carries nothing deck-, id-, or occurrence-shaped.
`grammar_rule_id` -> `grammar_rule.id` is a same-database FK (both tables
live here), not a cross-service one.

Every column here traces back to `tun/docs/03-data-model.md`'s `note`
schema exactly — no speculative columns, no narrowing either. Four additions
beyond that sketch, flagged as open questions in their originating change's
design.md and resolved during implementation:

- `updated_at`: cheap to add now, awkward to retrofit later if a future
  consumer wants to filter on "changed since" rather than only "created
  since" (`notes-read-api`'s `since` filters on this column).
- `deleted_at`: the concrete tombstone mechanism for `notes-schema`'s
  permanence rule. A `draft` note's row is hard-deleted; a `ready` note
  (therefore possibly already pulled) gets `deleted_at` set instead — its
  id stays resolvable, excluded from the read API's listing.
- `origin` (note-origin-provenance): every note positively asserts where
  it came from (`manual`/`capture`/`import`) instead of leaving provenance
  to be inferred from `capture_id`'s nullness.
- `import_ref` (note-origin-provenance): a reference, not a foreign key,
  to the external source an `origin=import` note was imported from — the
  import tool's candidate store is a local, non-service artifact.
"""

from __future__ import annotations

import datetime
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Sequence, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NOTE_TYPES = ("word", "expression", "listening", "pronunciation", "grammar")
NOTE_STATUSES = ("draft", "ready")
NOTE_ORIGINS = ("manual", "capture", "import")


class Base(DeclarativeBase):
    pass


class GrammarRule(Base):
    """Shared `X` across `type=grammar` notes (03-data-model.md) — multiple
    notes reference the same row so the explanation is stored once."""

    __tablename__ = "grammar_rule"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    html: Mapped[str] = mapped_column(Text, nullable=False)


class Capture(Base):
    """`captures-ingestion` spec: raw lexical intent plus its provenance —
    the immutable record of what was actually selected and where, as
    distinct from the note authored from it. **No `status` column**
    (design.md D2, supersedes `tun/docs/03-data-model.md`'s
    `inbox|promoted|discarded`): a capture auto-promotes to a draft note
    the instant it is ingested, so the promoted note's own `draft`/`ready`
    status is the only lifecycle — see `tun/docs/07-decisions.md`."""

    __tablename__ = "captures"
    __table_args__ = (
        # Shape-level only (D8) — per-shape required keys (`youtube`'s
        # video id, `web`'s url) are validated in the route, since a JSONB
        # CHECK can't express them readably.
        CheckConstraint("source ? 'web' OR source ? 'youtube'", name="ck_captures_source_shape"),
    )

    # Client-supplied, no default (D4) — the extension's offline-outbox
    # retries a request whose response it never saw; a server-generated id
    # would mint a duplicate on every such retry.
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    selected_text: Mapped[str] = mapped_column(Text, nullable=False)
    context_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # As captured, provider-native language codes and all (design.md D3) —
    # never rewritten when the promoted note's own translations are edited.
    translations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    # {youtube: videoId, cueStartMs, cueEndMs, url, title} | {web: url, title}
    # (tun/docs/03-data-model.md).
    source: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # A reference (sha256) to a blob already stored via POST /blobs, never
    # bytes (D5) — the WIDE padded clip; audio_sel_ms is the selection
    # range inside it (D6). Both nullable: a text capture has neither.
    audio_blob: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_sel_ms: Mapped[list | None] = mapped_column(JSONB, nullable=True)


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        CheckConstraint(f"type IN {NOTE_TYPES!r}", name="ck_notes_type"),
        CheckConstraint(f"status IN {NOTE_STATUSES!r}", name="ck_notes_status"),
        CheckConstraint(
            "type != 'grammar' OR grammar_rule_id IS NOT NULL", name="ck_notes_grammar_requires_rule"
        ),
        CheckConstraint(f"origin IN {NOTE_ORIGINS!r}", name="ck_notes_origin"),
        CheckConstraint(
            "origin <> 'capture' OR capture_id IS NOT NULL", name="ck_notes_capture_origin_requires_capture_id"
        ),
        CheckConstraint(
            "origin <> 'import' OR import_ref IS NOT NULL", name="ck_notes_import_origin_requires_import_ref"
        ),
        CheckConstraint(
            "origin <> 'manual' OR (capture_id IS NULL AND import_ref IS NULL)",
            name="ck_notes_manual_origin_has_no_provenance",
        ),
    )

    # A random id, not content-derived and not sequential — permanent even
    # once tombstoned (notes-schema spec), and never reused.
    id: Mapped[str] = mapped_column(Text, primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    # Set only when a `ready` note is deleted (tombstone); null otherwise.
    deleted_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Provenance; null for hand-authored entries. `ON DELETE RESTRICT`
    # (design.md D7): a capture is not deleted out from under a live note —
    # captures are not deleted in normal operation; a note is.
    capture_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("captures.id", ondelete="RESTRICT"), nullable=True
    )

    # Positively asserts where a note came from — see NOTE_ORIGINS. Never
    # null; "capture"/"import" is backed by capture_id/import_ref via the
    # check constraints above, and immutable once set (routes/notes.py).
    origin: Mapped[str] = mapped_column(Text, nullable=False)
    # A reference (source/source_note_id/run_id), not a foreign key —
    # the import tool's candidate store is a local, non-service artifact
    # that stabbur must not depend on (design.md D3, D42/D43).
    # none_as_null=True: without it, SQLAlchemy encodes a Python `None`
    # here as the JSON scalar `null` rather than a SQL NULL, which silently
    # defeats ck_notes_manual_origin_has_no_provenance's `IS NULL` check.
    import_ref: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), nullable=True)

    type: Mapped[str] = mapped_column(Text, nullable=False)
    source_lang: Mapped[str] = mapped_column(Text, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    translations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    transcription: Mapped[str | None] = mapped_column(Text, nullable=True)
    pos: Mapped[str | None] = mapped_column(Text, nullable=True)
    lemma: Mapped[str | None] = mapped_column(Text, nullable=True)
    inflections: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    # stabbur-editor-redesign D4: an ordered list of non-empty plain
    # sentences, one example each. Replaced the newline-joined text column
    # (migration d5e1a7c39f20 split it once); a JSONB array rather than a
    # child table because it mirrors `translations`, travels whole with the
    # note (read API, merge, duplicate) and nothing queries one example.
    examples: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default="[]")

    # A reference (sha256), not the bytes (D-N2) — not required for
    # status=ready, only for Mjolnir eligibility, which stabbur never checks.
    audio_blob: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_sel_ms: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    grammar_rule_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("grammar_rule.id"), nullable=True
    )

    # stabbur-internal display number only — unrelated to Mjolnir's card_no.
    seq: Mapped[int] = mapped_column(Integer, Sequence("notes_seq"), nullable=False, unique=True)

    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft")


# stabbur-editor-redesign D12: appearance preferences. The value colour is a
# preset name or "custom", in which case `value_color_custom` holds the
# operator's own #rrggbb (used as given in both themes).
SETTINGS_THEMES = ("auto", "light", "dark")
SETTINGS_VALUE_COLORS = ("blue", "teal", "violet", "orange", "custom")
SETTINGS_VALUE_COLOR_CUSTOM_PATTERN = "^#[0-9a-fA-F]{6}$"
# note-triage design D6: whether prefill runs the moment a triage note is
# presented, or only when the operator presses the fill control.
SETTINGS_PREFILL_TIMINGS = ("on_open", "on_demand")
# triage-editor-ux-fixes design D3: whether Send to back/Skip/Go to previous
# save the card being left before moving on (autosave), or never do (manual —
# only the explicit Save action persists edits).
SETTINGS_TRIAGE_NAVIGATE_SAVE_MODES = ("autosave", "manual")
# triage-editor-ux-fixes examples-prefill follow-up: bounds on the two
# examples-prefill scalars below — generous enough for any real use, tight
# enough to reject a fat-fingered value outright rather than let the walk
# hammer every configured provider or paste in an unreadable wall of text.
SETTINGS_EXAMPLES_COUNT_RANGE = (1, 10)
SETTINGS_EXAMPLES_MAX_PROVIDERS_RANGE = (1, 10)
# stabbur-prefill-and-settings-fixes D5: K, how many sentences the Examples
# SUGGESTION SHEET asks each enabled provider for. Every examples lookup is
# made at this size and prefill slices its own M from the same answer, which
# is why M <= K is an invariant the API enforces. Capped at 10 because smia
# clamps `limit` to 1-10.
SETTINGS_EXAMPLES_SHEET_COUNT_RANGE = (1, 10)
# ytdlp-client-unification follow-up: how many seconds before and after a
# filmot/manual-link timecode to capture — NOT symmetrical (operator
# feedback: a word can sit asymmetrically relative to where a given
# source's timecode actually marks it, e.g. filmot's convention tends to
# need more lead-in than trail-off). Two independent values, same bound on
# each: generous enough by default (5/5) that the original symmetric ±5s
# behavior is unchanged until the operator tunes it, tight enough that a
# fat-fingered value can't demand a multi-minute download.
SETTINGS_YOUTUBE_CLIP_BEFORE_SEC_RANGE = (1, 30)
SETTINGS_YOUTUBE_CLIP_AFTER_SEC_RANGE = (1, 30)


class Settings(Base):
    """operator-settings (design D1/D2): a single operator-preferences row.
    stabbur is single-operator behind one shared token, so preferences are
    singular by construction — `id` is pinned to 1 and the check constraint
    below is the entire "at most one row" guard, no further uniqueness
    machinery needed.

    Every scalar preference is nullable: unset means "use the code-level
    default" (settings_store.py), not "row doesn't exist yet" — the row is
    created the first time any preference is written, never seeded by the
    migration (D2 — a seeded row would freeze defaults at migration time)."""

    __tablename__ = "settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_settings_singleton"),
        CheckConstraint(f"theme IS NULL OR theme IN {SETTINGS_THEMES!r}", name="ck_settings_theme"),
        CheckConstraint(
            f"value_color IS NULL OR value_color IN {SETTINGS_VALUE_COLORS!r}", name="ck_settings_value_color"
        ),
        CheckConstraint(
            f"value_color_custom IS NULL OR value_color_custom ~ '{SETTINGS_VALUE_COLOR_CUSTOM_PATTERN}'",
            name="ck_settings_value_color_custom",
        ),
        CheckConstraint(
            f"prefill_timing IS NULL OR prefill_timing IN {SETTINGS_PREFILL_TIMINGS!r}",
            name="ck_settings_prefill_timing",
        ),
        CheckConstraint(
            f"triage_navigate_save IS NULL OR triage_navigate_save IN {SETTINGS_TRIAGE_NAVIGATE_SAVE_MODES!r}",
            name="ck_settings_triage_navigate_save",
        ),
        CheckConstraint(
            "examples_count IS NULL OR examples_count BETWEEN "
            f"{SETTINGS_EXAMPLES_COUNT_RANGE[0]} AND {SETTINGS_EXAMPLES_COUNT_RANGE[1]}",
            name="ck_settings_examples_count",
        ),
        CheckConstraint(
            "examples_max_providers IS NULL OR examples_max_providers BETWEEN "
            f"{SETTINGS_EXAMPLES_MAX_PROVIDERS_RANGE[0]} AND {SETTINGS_EXAMPLES_MAX_PROVIDERS_RANGE[1]}",
            name="ck_settings_examples_max_providers",
        ),
        CheckConstraint(
            "examples_sheet_count IS NULL OR examples_sheet_count BETWEEN "
            f"{SETTINGS_EXAMPLES_SHEET_COUNT_RANGE[0]} AND {SETTINGS_EXAMPLES_SHEET_COUNT_RANGE[1]}",
            name="ck_settings_examples_sheet_count",
        ),
        # D5: M <= K, enforced on the PAIR. routes/settings.py checks it
        # first for a readable 400, but that check is a read-then-write: two
        # concurrent PATCHes, one raising M and one lowering K, can each read
        # a state its own change is valid against and both pass. Optimistic
        # saves make overlapping writes ordinary, so the invariant lives
        # where it cannot be raced.
        CheckConstraint(
            "examples_count IS NULL OR examples_sheet_count IS NULL "
            "OR examples_count <= examples_sheet_count",
            name="ck_settings_examples_count_within_sheet_count",
        ),
        CheckConstraint(
            "youtube_clip_before_sec IS NULL OR youtube_clip_before_sec BETWEEN "
            f"{SETTINGS_YOUTUBE_CLIP_BEFORE_SEC_RANGE[0]} AND {SETTINGS_YOUTUBE_CLIP_BEFORE_SEC_RANGE[1]}",
            name="ck_settings_youtube_clip_before_sec",
        ),
        CheckConstraint(
            "youtube_clip_after_sec IS NULL OR youtube_clip_after_sec BETWEEN "
            f"{SETTINGS_YOUTUBE_CLIP_AFTER_SEC_RANGE[0]} AND {SETTINGS_YOUTUBE_CLIP_AFTER_SEC_RANGE[1]}",
            name="ck_settings_youtube_clip_after_sec",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    # Per enrichment kind: {"order": [provider, ...], "disabled": [provider, ...]}.
    # Ordering and enablement only (D43) — never provider definitions,
    # endpoints, or credentials, which stay smia's own (design D3/Non-Goals).
    provider_prefs: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    override_prefill: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    default_target_langs: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    prefill_timing: Mapped[str | None] = mapped_column(Text, nullable=True)
    triage_navigate_save: Mapped[str | None] = mapped_column(Text, nullable=True)
    # examples-prefill: how many example sentences the triage belt's
    # automatic context-text fill aims for, and how many configured
    # providers (in order, skipping any that answer empty) it's allowed to
    # draw from to reach that count — was a hardcoded "first provider that
    # answers, exactly 3 sentences" walk before this.
    examples_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    examples_max_providers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # stabbur-prefill-and-settings-fixes D5: K. NULL means "not chosen yet",
    # which read_scalars resolves to max(5, examples_count) rather than a
    # flat 5 — an operator whose M was already above 5 before this column
    # existed must not be handed a stored state that breaks M <= K.
    examples_sheet_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # stabbur-triage-queues D1: the operator's own saved triage queues, each
    # a named filter set with its own sort. Stored here rather than in the
    # browser because a queue is most useful on the phone and localStorage
    # does not travel. Shape: [{id, name, filters: {...}, sort}]. The three
    # built-in origin queues are NOT stored — they are synthesised, so they
    # cannot be edited or deleted and cannot drift from their definition.
    triage_queues: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    # stabbur-editor-redesign D12 — see SETTINGS_THEMES / SETTINGS_VALUE_COLORS.
    theme: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_color: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_color_custom: Mapped[str | None] = mapped_column(Text, nullable=True)
    # ytdlp-client-unification follow-up: operator-adjustable before/after
    # window (seconds) for a filmot/manual-link timecode capture — two
    # independent values, not a symmetric +/-, since a word doesn't
    # necessarily sit symmetrically around where a given source's timecode
    # marks it. NULL means "use the code-level default" (settings_store.py),
    # same convention as every other scalar here.
    youtube_clip_before_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    youtube_clip_after_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
