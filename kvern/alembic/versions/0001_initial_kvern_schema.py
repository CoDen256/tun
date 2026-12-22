"""initial kvern schema

Revision ID: 0001_kvern
Revises:
Create Date: 2026-12-22

The whole of design K2's database half in one revision: the catalogue, the
crawl's progress and history, the operator's own data, and the word-form
table. One revision because kvern has never been deployed — there is no
installed schema for this to migrate FROM, and splitting a first schema into
steps only invents an order nobody will ever replay.

Idempotent against an existing database in the one way that matters: it is
guarded by alembic's own version table, and `postgres/init/bootstrap.sh` has
already made the `kvern` role the owner of `public` before this runs (see the
schema-ownership comment there — restoring a dump as the superuser is what
makes that necessary).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

#: The same two variants `db/models.py` declares, for the same reason: the
#: production database is Postgres and always will be (D155), but the tests
#: run this migration against a throwaway SQLite file — and `jsonb` has no
#: SQLite spelling, while SQLite only auto-increments a column declared
#: exactly `INTEGER PRIMARY KEY`. Postgres still gets `jsonb` and `bigserial`.
JSON_COLUMN = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
BIG_KEY = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

revision = "0001_kvern"
down_revision = None
branch_labels = None
depends_on = None

EPISODE_STATES = ("subtitled", "none", "geo", "expired", "upcoming", "failed", "waiting")
SHOW_STATES = ("sub", "none", "geo", "exp", "soon", "waiting")
RUN_KINDS = ("full", "trial", "nightly", "manual", "throttle", "recheck")


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("search_pos", sa.Integer(), nullable=False, server_default="1000"),
        sa.Column("search_on", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("crawl_pos", sa.Integer(), nullable=False, server_default="1000"),
        sa.Column("crawl_on", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("first_seen", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("cells", sa.Text(), nullable=False, server_default=""),
    )

    op.create_table(
        "shows",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("category_id", sa.String(64), sa.ForeignKey("categories.id"), nullable=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("original_title", sa.Text(), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False, server_default="series"),
        sa.Column("series_type", sa.String(16), nullable=True),
        sa.Column("year_from", sa.Integer(), nullable=True),
        sa.Column("year_to", sa.Integer(), nullable=True),
        sa.Column("state", sa.String(16), nullable=False, server_default="waiting"),
        sa.Column("language", sa.String(8), nullable=True),
        sa.Column("translated", sa.String(8), nullable=False, server_default="unknown"),
        sa.Column("ignored", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("seasons_pending", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("state IN " + str(SHOW_STATES), name="ck_shows_state"),
    )
    op.create_index("ix_shows_category", "shows", ["category_id"])
    op.create_index("ix_shows_state", "shows", ["state"])
    op.create_index("ix_shows_next_check", "shows", ["next_check_at"])

    op.create_table(
        "seasons",
        sa.Column("id", sa.String(192), primary_key=True),
        sa.Column("show_id", sa.String(128), sa.ForeignKey("shows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("nrk_id", sa.String(128), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("number", sa.Integer(), nullable=True),
        sa.Column("sort_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fetched", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_seasons_show", "seasons", ["show_id"])

    # `runs` before `programmes`: the latter carries last_run_id.
    op.create_table(
        "runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="running"),
        sa.Column("lines_added", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("programmes_done", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failures", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("detail", JSON_COLUMN, nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.CheckConstraint("kind IN " + str(RUN_KINDS), name="ck_runs_kind"),
    )
    op.create_index("ix_runs_started", "runs", ["started_at"])

    op.create_table(
        "programmes",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("show_id", sa.String(128), sa.ForeignKey("shows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("season_id", sa.String(192), sa.ForeignKey("seasons.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("original_title", sa.Text(), nullable=True),
        sa.Column("season_number", sa.Integer(), nullable=True),
        sa.Column("episode_number", sa.Integer(), nullable=True),
        sa.Column("dated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("aired_on", sa.Date(), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("state", sa.String(16), nullable=False, server_default="waiting"),
        sa.Column("geo_blocked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("available_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("available_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("subtitle_url", sa.Text(), nullable=True),
        sa.Column("subtitle_label", sa.Text(), nullable=True),
        sa.Column("subtitle_sha256", sa.String(64), nullable=True),
        sa.Column("subtitle_fetched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("line_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("language", sa.String(8), nullable=True),
        sa.Column("translated", sa.String(8), nullable=False, server_default="unknown"),
        sa.Column("ignored", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("fail_reason", sa.Text(), nullable=True),
        sa.Column("fail_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recheck_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recheck_result", sa.Text(), nullable=True),
        sa.Column("last_run_id", sa.Integer(), sa.ForeignKey("runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("refetch_after", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("state IN " + str(EPISODE_STATES), name="ck_programmes_state"),
    )
    op.create_index("ix_programmes_show", "programmes", ["show_id"])
    op.create_index("ix_programmes_state", "programmes", ["state"])
    op.create_index("ix_programmes_year", "programmes", ["year"])
    op.create_index("ix_programmes_refetch", "programmes", ["refetch_after"])

    op.create_table(
        "run_items",
        sa.Column("id", BIG_KEY, primary_key=True, autoincrement=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("programme_id", sa.String(128), nullable=True),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False, server_default=""),
        sa.Column("kind", sa.String(8), nullable=False, server_default="ok"),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_run_items_run", "run_items", ["run_id", "position"])

    op.create_table(
        "word_forms",
        sa.Column("id", BIG_KEY, primary_key=True, autoincrement=True),
        sa.Column("form", sa.String(64), nullable=False),
        sa.Column("paradigm", sa.String(32), nullable=False),
        sa.UniqueConstraint("form", "paradigm", name="uq_word_forms_form_paradigm"),
    )
    op.create_index("ix_word_forms_form", "word_forms", ["form"])
    op.create_index("ix_word_forms_paradigm", "word_forms", ["paradigm"])

    op.create_table(
        "settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("group_by_show", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("default_sort", sa.String(16), nullable=False, server_default="best"),
        sa.Column("lead_seconds", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("nightly", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("nightly_time", sa.String(5), nullable=False, server_default="03:00"),
        sa.Column("rps", sa.Float(), nullable=False, server_default="1"),
        sa.Column("reread_week", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("recheck_month", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("crawl_started", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("crawl_running", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("check_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retry_requested_run", sa.Integer(), nullable=True),
        sa.Column("trial_requested", sa.Integer(), nullable=True),
        sa.Column("backup_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("crawler_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("throttled_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("now_label", sa.Text(), nullable=True),
        sa.Column("shuffle_seed", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("archive_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archive_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("archive_files", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("archive_state", sa.String(16), nullable=False, server_default="idle"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    # The one row. Created here rather than lazily, so every reader can assume
    # it exists and no request path contains an INSERT that two requests could
    # race on.
    op.execute("INSERT INTO settings (id) VALUES (1) ON CONFLICT (id) DO NOTHING")

    op.create_table(
        "saved_searches",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("off_forms", JSON_COLUMN, nullable=False, server_default="[]"),
        sa.Column("filters", JSON_COLUMN, nullable=False, server_default="{}"),
        sa.Column("sort", sa.String(16), nullable=False, server_default="best"),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_opened_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "recent_searches",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("query", sa.Text(), nullable=False, unique=True),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "ignores",
        sa.Column("scope", sa.String(8), primary_key=True),
        sa.Column("nrk_id", sa.String(128), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("scope IN ('show','episode')", name="ck_ignores_scope"),
    )

    op.create_table(
        "archive_years",
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("content_digest", sa.String(64), nullable=False),
        sa.Column("programmes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("written_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    for table in (
        "archive_years", "ignores", "recent_searches", "saved_searches", "settings",
        "word_forms", "run_items", "programmes", "runs", "seasons", "shows", "categories",
    ):
        op.drop_table(table)
