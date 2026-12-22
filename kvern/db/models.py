"""
db/models.py — the `kvern` database (design K2).

WHAT LIVES HERE AND WHAT DOES NOT. Three stores, each with one job:

  * the FILES on `kvern_data` are the original copy (paths.py);
  * THIS database holds the catalogue, the states, crawl progress and
    history, the settings, saved and recent searches, and the ignores;
  * the SEARCH INDEX is disposable and holds nothing that is not derivable
    from the other two.

So every table below is either (a) the operator's own data, which is in the
daily backup and cannot be recreated, or (b) catalogue data, which can be
re-read from NRK or restored from a yearly archive. `bin/_check_backup_sources.py`
holds kvern to that split: the (b) tables are excluded from the dump by name
and each has its source declared there.

IDS ARE NRK'S OWN, everywhere. `shows.id` is a series id, `programmes.id` a
programme id, `categories.id` a category id. That is what makes an ignore
survive a full rebuild of the catalogue (K14) and what makes a restore from
the archives land on the same rows.
"""

from __future__ import annotations

from sqlalchemy import (
    JSON,
    BigInteger,
    Integer,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

#: JSONB in production, plain JSON anywhere else. The production database is
#: Postgres and always will be (D155), but the tests that are ABOUT something
#: else — the API's shapes, the ranking, the links endpoint — run against a
#: throwaway SQLite file, and a type only Postgres knows would make every one
#: of them need a cluster. Same column, same behaviour, one spelling.
JSON_COLUMN = JSON().with_variant(JSONB(), "postgresql")

#: An auto-incrementing 64-bit key. SQLite only auto-increments a column
#: declared exactly `INTEGER PRIMARY KEY` — a `BIGINT` one is NOT NULL with
#: no default, so every insert fails — and the tests that run on a throwaway
#: SQLite file need these two tables. Postgres is unaffected: it still gets
#: `bigserial`.
BIG_KEY = BigInteger().with_variant(Integer(), "sqlite")


class Base(DeclarativeBase):
    pass


# --------------------------------------------------------------------------
# The catalogue (spec kvern-catalogue). Rebuildable: excluded from the daily
# dump, restorable from the yearly archives.
# --------------------------------------------------------------------------

#: Every state an episode can be in (spec "Each episode has exactly one
#: state"). `waiting` is the only one that means "not finished yet", so the
#: crawler's resume point is simply the next waiting programme — which is why
#: progress needs no table of its own (K5).
EPISODE_STATES = ("subtitled", "none", "geo", "expired", "upcoming", "failed", "waiting")

#: A show's state is derived from its episodes (K11) and `ignored` overrides
#: all of them — but ignoring is a flag, not a state, so that un-ignoring
#: restores the derived one without recomputation.
SHOW_STATES = ("sub", "none", "geo", "exp", "soon", "waiting")


class Category(Base):
    """NRK's own categories (spec "Categories come from NRK").

    TWO ORDERS, TWO SWITCHES, ONE ROW. The operator's "Order in results" and
    "Order of download" are independent lists over the same categories
    (spec "Category lists in settings"), and keeping them as two columns on
    one row is what makes "neither list affects the other" true by
    construction rather than by care.

    A category NRK adds later appears at the bottom of both, switched on:
    `search_pos` and `crawl_pos` default to a value past every existing one.
    """

    __tablename__ = "categories"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)

    search_pos: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    search_on: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    crawl_pos: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    crawl_on: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    first_seen: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now())

    #: THE MAP OF THE CRAWL (design K12), one character per finished hundred
    #: programmes: `s` subtitled, `n` no subtitles, `g` Norway only, `f`
    #: failed. Stored rather than recomputed because K12 requires that "a
    #: square never changes after it appears" — a square is decided from the
    #: proportions AT THE MOMENT its hundredth programme finished, and
    #: recomputing from today's proportions would repaint the past every time
    #: the mix shifted.
    cells: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Show(Base):
    """A series, or a standalone programme standing in for one.

    `state`, `language` and `translated` are DERIVED and stored: derived
    because K11 defines them in terms of the episodes, stored because the
    library's seven counts and the search filters would otherwise be a
    correlated subquery per row. `crawl/states.py` owns recomputing them, and
    nothing else writes them.
    """

    __tablename__ = "shows"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    category_id: Mapped[str | None] = mapped_column(ForeignKey("categories.id"), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_title: Mapped[str | None] = mapped_column(Text, nullable=True)

    #: `series` or `program`. A standalone programme is wrapped in a show of
    #: one so the library, the show page and the grouping have exactly one
    #: shape to render.
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="series")
    #: NRK's own `sequential` / `standard` / `news`. Decides whether the
    #: episodes arrived with the series (one request) or need one request per
    #: season (K5) — and therefore how many requests the estimate must plan
    #: for.
    series_type: Mapped[str | None] = mapped_column(String(16), nullable=True)

    year_from: Mapped[int | None] = mapped_column(Integer, nullable=True)
    year_to: Mapped[int | None] = mapped_column(Integer, nullable=True)

    state: Mapped[str] = mapped_column(String(16), nullable=False, default="waiting")
    #: The rollup of its subtitled episodes' own classification (K10), used
    #: for the show page's "Nynorsk" line. The per-line filter uses the
    #: PROGRAMME's value, which is the one that can be right for a show whose
    #: episodes differ.
    language: Mapped[str | None] = mapped_column(String(8), nullable=True)
    #: `no` / `yes` / `unknown` (K9). Only `yes` is hidden by default, so a
    #: show kvern is unsure about is never silently missing from results.
    translated: Mapped[str] = mapped_column(String(8), nullable=False, default="unknown")

    #: Set from `ignores`, kept here as well so the library and the search
    #: filters are one join lighter. `crawl/ignores.py` writes both together.
    ignored: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    #: K13's monthly spread: the nightly check takes the shows whose
    #: `next_check` has come, which lets one thirtieth of the catalogue be
    #: due on any given night without a modulo over row ids.
    last_checked_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_check_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: Seasons listed but not yet read. Nonzero means pass 3 still owes this
    #: show requests, which is what the "about" in the estimate is about (K5).
    seasons_pending: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    category = relationship("Category")
    programmes = relationship("Programme", back_populates="show", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_shows_category", "category_id"),
        Index("ix_shows_state", "state"),
        Index("ix_shows_next_check", "next_check_at"),
        CheckConstraint("state IN " + str(SHOW_STATES), name="ck_shows_state"),
    )


class Season(Base):
    """A season of a show. Only its identity and order matter — everything the
    UI shows about an episode is on the episode."""

    __tablename__ = "seasons"

    id: Mapped[str] = mapped_column(String(192), primary_key=True)
    show_id: Mapped[str] = mapped_column(ForeignKey("shows.id", ondelete="CASCADE"), nullable=False)
    nrk_id: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: The number the show page prints as its heading. Monthly news seasons
    #: carry a year here (`2024`), ordinary ones a season number — the UI
    #: tells them apart by magnitude exactly as the mockup does.
    number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: False until the season's episode list has been read, so a crash
    #: between listing the seasons and reading one does not lose the rest.
    fetched: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    __table_args__ = (Index("ix_seasons_show", "show_id"),)


class Programme(Base):
    """One episode, or one standalone programme. The crawl's unit of work and
    its unit of progress.

    THE RESUME POINT (spec "The first full crawl ... survives restarts"). The
    row's `state` is written in the SAME TRANSACTION as the result it
    describes, so there is no moment at which a subtitle file exists and the
    row does not, or the other way round. `waiting` therefore means exactly
    "not finished", and a crawler that starts again simply asks for the next
    waiting programme in the operator's category order. No lock, no queue, no
    cursor to get out of step with reality.
    """

    __tablename__ = "programmes"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    show_id: Mapped[str] = mapped_column(ForeignKey("shows.id", ondelete="CASCADE"), nullable=False)
    season_id: Mapped[str | None] = mapped_column(
        ForeignKey("seasons.id", ondelete="SET NULL"), nullable=True
    )

    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    original_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    season_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    episode_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: True when NRK identifies the episode by its date rather than a number
    #: (every news programme), which is the only thing the UI needs in order
    #: to print "21 Dec 2024" instead of "S2 E4".
    dated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    aired_on: Mapped[object | None] = mapped_column(Date, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    state: Mapped[str] = mapped_column(String(16), nullable=False, default="waiting")
    geo_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    available_from: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    available_to: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)

    subtitle_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtitle_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Of the file as NRK served it. The week-later refetch (K13) replaces the
    #: stored original only when this changes, so an unchanged recheck costs
    #: no archive rewrite.
    subtitle_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subtitle_fetched_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    line_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    #: Derived from the stored original (K10) and from the stored track list
    #: plus the original title (K9). Both are recomputed by
    #: `scripts/reclassify.py` with no request to NRK.
    language: Mapped[str | None] = mapped_column(String(8), nullable=True)
    translated: Mapped[str] = mapped_column(String(8), nullable=False, default="unknown")

    ignored: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    fail_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    fail_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_checked_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: "Check again", from the show page. The UI writes the wish and the
    #: crawler grants it through the ONE rate limiter (design K1/K6), which is
    #: what keeps a button press from being a request that bypasses the speed
    #: the operator chose. Cleared by the crawler, which puts its answer in
    #: `recheck_result` for the button to read.
    recheck_requested_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recheck_result: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: The run that last finished this programme. The trial's "the full crawl
    #: later skips those programmes" is simply "its state is no longer
    #: waiting"; this column is what lets a run's history list what IT did.
    last_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("runs.id", ondelete="SET NULL"), nullable=True
    )
    #: When the subtitles were first stored. The week-later refetch asks for
    #: programmes whose file is between 7 and 8 days old and not yet refetched.
    refetch_after: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)

    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    show = relationship("Show", back_populates="programmes")

    __table_args__ = (
        Index("ix_programmes_show", "show_id"),
        Index("ix_programmes_state", "state"),
        Index("ix_programmes_year", "year"),
        Index("ix_programmes_refetch", "refetch_after"),
        CheckConstraint("state IN " + str(EPISODE_STATES), name="ck_programmes_state"),
    )


class WordForm(Base):
    """Norsk Ordbank, both written standards, flattened (design K8).

    One row per (form, paradigm). A typed word is looked up by `form`, which
    yields its paradigms, and every form of those paradigms is its form set —
    which is why `var` correctly brings both `er` and `varer`.

    Rebuildable from the read-only mount, so it is excluded from the dump.
    """

    __tablename__ = "word_forms"

    id: Mapped[int] = mapped_column(BIG_KEY, primary_key=True, autoincrement=True)
    #: Lowercased.
    form: Mapped[str] = mapped_column(String(64), nullable=False)
    #: Ordbank's own lemma id, prefixed by the standard so the two files
    #: cannot collide: `nb:12345`, `nn:12345`.
    paradigm: Mapped[str] = mapped_column(String(32), nullable=False)

    __table_args__ = (
        UniqueConstraint("form", "paradigm", name="uq_word_forms_form_paradigm"),
        Index("ix_word_forms_form", "form"),
        Index("ix_word_forms_paradigm", "paradigm"),
    )


# --------------------------------------------------------------------------
# The crawl (spec kvern-crawler). History is the operator's, progress is not.
# --------------------------------------------------------------------------

RUN_KINDS = ("full", "trial", "nightly", "manual", "throttle", "recheck")


class Run(Base):
    """One row per full crawl, trial, check, or pause NRK asked for (spec
    "Every run is kept in a history"). The operator's record of what the
    machine did, so it is in the daily backup."""

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: `running` / `done` / `stopped` / `failed`.
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")

    lines_added: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    programmes_done: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: Trial counts, the throttle's wait, the catalogue's request count — the
    #: few numbers a particular kind of run reports and no other does.
    detail: Mapped[dict | None] = mapped_column(JSON_COLUMN, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_runs_started", "started_at"),
        CheckConstraint("kind IN " + str(RUN_KINDS), name="ck_runs_kind"),
    )


class RunItem(Base):
    """A line in a run's details: a programme with the lines it added, or the
    reason it added none. Capped per run by the writer — the history says
    "35 more programmes" rather than keeping 35,000 rows nobody opens."""

    __tablename__ = "run_items"

    id: Mapped[int] = mapped_column(BIG_KEY, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), nullable=False)
    programme_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    label: Mapped[str] = mapped_column(Text, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    #: `ok` or `fail`. "Try failed again" picks up exactly the `fail` ones.
    kind: Mapped[str] = mapped_column(String(8), nullable=False, default="ok")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (Index("ix_run_items_run", "run_id", "position"),)


# --------------------------------------------------------------------------
# The operator's own data (spec kvern-archive, "The operator's own data is in
# the daily backup"). None of this can be recreated from NRK.
# --------------------------------------------------------------------------


class Setting(Base):
    """One row, id 1 — the settings page, and the crawl's WANTED state.

    THE TWO PROCESSES MEET HERE (design K1). The UI writes what it wants
    (`crawl_running`, `rps`, `check_requested_at`, `backup_requested_at`) and
    the crawler reads this row before every request. That is the whole reason
    a changed speed or a reordered category applies from the next programme
    with nothing restarted — and the reason there is no second place where
    "is the crawl running" could be recorded and disagree.
    """

    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)

    # Results
    group_by_show: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    default_sort: Mapped[str] = mapped_column(String(16), nullable=False, default="best")
    #: 0, 3 or 6 seconds. "never before the start" is applied when the link is
    #: built, not here.
    lead_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=3)

    # Crawler
    nightly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    nightly_time: Mapped[str] = mapped_column(String(5), nullable=False, default="03:00")
    rps: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    reread_week: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    recheck_month: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    #: The wanted state. `crawl_started` stays false until the operator
    #: presses Start the first time, which is what makes the button read
    #: "Start" and what keeps kvern from touching NRK on a fresh deploy.
    crawl_started: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    crawl_running: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    check_requested_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_requested_run: Mapped[int | None] = mapped_column(Integer, nullable=True)
    trial_requested: Mapped[int | None] = mapped_column(Integer, nullable=True)
    backup_requested_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)

    #: Written by the crawler, read by the UI: "Crawler is not running" and
    #: the mill that stands still are this column going stale.
    crawler_heartbeat_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: Set when NRK answers 429. Every request — crawl, check and "Check
    #: again" alike — waits for it (spec "One speed limit covers every
    #: request"), and the crawler page reads the time off it.
    throttled_until: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: The programme the crawler is on, for the line under the big number.
    now_label: Mapped[str | None] = mapped_column(Text, nullable=True)

    #: Bumped every time Shuffle is chosen, so a shuffled page stays stable
    #: while scrolling and is different the next time (spec "Other sort
    #: orders").
    shuffle_seed: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    #: Last finished archive write, for the Backup section's one line.
    archive_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    archive_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    archive_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    archive_state: Mapped[str] = mapped_column(String(16), nullable=False, default="idle")

    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SavedSearch(Base):
    """A starred search, with everything needed to reproduce it exactly:
    query, the forms that were switched off, the filters and the sort (spec
    "Saved searches show what is new").

    "N new" is NOT stored. It is counted at read time as the matching lines
    indexed since `last_opened_at`, so it is automatically right after an
    ignore, a switched-off category or a restore — none of which know
    anything about saved searches.
    """

    __tablename__ = "saved_searches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    off_forms: Mapped[list] = mapped_column(JSON_COLUMN, nullable=False, default=list)
    filters: Mapped[dict] = mapped_column(JSON_COLUMN, nullable=False, default=dict)
    sort: Mapped[str] = mapped_column(String(16), nullable=False, default="best")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_opened_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class RecentSearch(Base):
    """The last seven DIFFERENT searches. Trimmed on write, so the table is
    the list rather than a log the reader has to deduplicate."""

    __tablename__ = "recent_searches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    used_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Ignore(Base):
    """A show or an episode the operator does not want to see.

    KEYED BY NRK'S OWN ID, with no foreign key on purpose (K14): an ignore
    restored from the daily dump into an empty kvern has to survive until the
    crawl re-creates the row it refers to. A foreign key would make the
    restore fail at exactly the moment the backup is worth having.
    """

    __tablename__ = "ignores"

    scope: Mapped[str] = mapped_column(String(8), primary_key=True)  # show | episode
    nrk_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (CheckConstraint("scope IN ('show','episode')", name="ck_ignores_scope"),)


class ArchiveYear(Base):
    """One row per yearly archive (K14): what is in it, and the fingerprint of
    what it was made from.

    `content_digest` is why "a second press with nothing changed rewrites
    none" is a fact rather than a timestamp comparison: it is computed from
    the programmes of that year and their subtitle hashes, so a year is
    rewritten exactly when its content differs.
    """

    __tablename__ = "archive_years"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    content_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    programmes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    written_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
