"""initial ore schema: the answers table and the single-row settings store

ore-calst-clone task 3.1 (design §7). `ore_answers` is append-only; every
progress view is computed from it. `ore_settings` holds exactly one row
(id = 1, enforced by a CHECK), inserted here with the defaults the spec
names: Oslo, mixed speakers off, autoplay on, rounds of 10, system theme.
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a0e1c2d3b4f5"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ore_answers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("round_id", sa.String(64), nullable=False),
        sa.Column("round_label", sa.Text()),
        sa.Column("round_len", sa.Integer(), nullable=False),
        sa.Column("item", sa.Integer(), nullable=False),
        sa.Column("exercise_id", sa.String(32), nullable=False),
        sa.Column("mode", sa.String(16), nullable=False),
        sa.Column("target", sa.Text(), nullable=False),
        # JSONB on Postgres; plain JSON elsewhere (a disposable SQLite test instance).
        sa.Column("pair", sa.JSON().with_variant(postgresql.JSONB(), "postgresql")),
        sa.Column("played_word", sa.Text()),
        sa.Column("played_dialect", sa.String(32)),
        sa.Column("played_voice", sa.String(1)),
        sa.Column("played_file", sa.Text()),
        sa.Column("choice", sa.Text()),
        sa.Column("grade", sa.SmallInteger()),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("setting", sa.String(32)),
        sa.CheckConstraint("grade IS NULL OR grade BETWEEN 0 AND 2", name="ore_answers_grade_range"),
    )
    op.create_index("ix_ore_answers_at", "ore_answers", ["at"])
    op.create_index("ix_ore_answers_round_id", "ore_answers", ["round_id"])
    op.create_index("ix_ore_answers_exercise_id", "ore_answers", ["exercise_id"])

    op.create_table(
        "ore_settings",
        sa.Column("id", sa.SmallInteger(), primary_key=True),
        sa.Column("dialect", sa.String(32), nullable=False),
        sa.Column("mixed", sa.Boolean(), nullable=False),
        sa.Column("autoplay", sa.Boolean(), nullable=False),
        sa.Column("round_len", sa.SmallInteger(), nullable=False),
        sa.Column("theme", sa.String(8), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("id = 1", name="ore_settings_single_row"),
        sa.CheckConstraint("round_len IN (5, 10, 20)", name="ore_settings_round_len"),
        sa.CheckConstraint("theme IN ('system', 'light', 'dark')", name="ore_settings_theme"),
    )
    op.execute("INSERT INTO ore_settings (id, dialect, mixed, autoplay, round_len, theme) "
               "VALUES (1, 'Oslo', false, true, 10, 'system')")


def downgrade() -> None:
    op.drop_table("ore_settings")
    op.drop_index("ix_ore_answers_exercise_id", table_name="ore_answers")
    op.drop_index("ix_ore_answers_round_id", table_name="ore_answers")
    op.drop_index("ix_ore_answers_at", table_name="ore_answers")
    op.drop_table("ore_answers")
