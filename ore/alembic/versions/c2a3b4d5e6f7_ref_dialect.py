"""answers: the reference dialect of a cross-dialect Match trial

ore-best-streak-and-cross-dialect task 3.2. Nullable text; never affects
cells (credit goes by played_dialect, the target's dialect). Harmless to roll back.
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c2a3b4d5e6f7"
down_revision: Union[str, None] = "b1f2a3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("ore_answers", sa.Column("ref_dialect", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("ore_answers", "ref_dialect")
