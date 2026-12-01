"""pair resets, and the index progress per dialect reads by

ore-progress-per-dialect task 1.1 (design §1, §3). `ore_pair_resets` holds
one row per "Clear progress" on a pair; `undone_at` marks an undo. The index
on answers serves the per-cell scan (exercise, mode, dialect, time).
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b1f2a3c4d5e6"
down_revision: Union[str, None] = "a0e1c2d3b4f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ore_pair_resets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("exercise_id", sa.String(32), nullable=False),
        sa.Column("pair_key", sa.Text(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("undone_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_ore_pair_resets_item", "ore_pair_resets", ["exercise_id", "pair_key"])
    op.create_index("ix_ore_answers_cell", "ore_answers", ["exercise_id", "mode", "played_dialect", "at"])


def downgrade() -> None:
    op.drop_index("ix_ore_answers_cell", table_name="ore_answers")
    op.drop_index("ix_ore_pair_resets_item", table_name="ore_pair_resets")
    op.drop_table("ore_pair_resets")
