"""filmot_channel: the operator's YouTube channel allowlist

`link-providers` L2. `filmot_channels` searches the enabled rows, in
`position` order. **No data migration**: the table starts empty and an
empty allowlist is a defined state — `filmot_channels` is simply withheld
from `/links` until the operator adds a channel (seeding the ten channels
is an operator act, in OPERATOR-CHECKLIST.md, not a migration).

The `/links` cache rows are cleared here, not left: both filmot URLs change
in this change (`hideDeleted=1` is added, correcting `dictcc-parsing-fixes`
D4), so every stored `links` payload is stale the moment this runs.
`lookup_cache` is a cache — nothing is lost.

Revision ID: b4e7d1a95c23
Revises: e8a1c3f5b7d2
Create Date: 2026-12-15

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b4e7d1a95c23"
down_revision: Union[str, None] = "e8a1c3f5b7d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "filmot_channel",
        sa.Column("channel_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("channel_id"),
    )
    op.execute("DELETE FROM lookup_cache WHERE kind = 'links'")


def downgrade() -> None:
    op.drop_table("filmot_channel")
