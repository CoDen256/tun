"""speaker_dialect: the operator's speaker -> dialect assignments

`tts-afterfixes` TA3. dict.cc names its contributor but no dialect, so the
mapping is the operator's own, made from the `/smia/` speakers page. Keyed
on (provider, speaker) so any provider that names speakers can use it.

Revision ID: c2f8a41d7b03
Revises: a3e8d71c9f26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c2f8a41d7b03"
down_revision: Union[str, None] = "a3e8d71c9f26"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # TA14 makes pre-change `/tts` rows unreachable by bumping the cache
    # key, so they are dead weight — but the speakers list (TA3) derives
    # "every speaker heard" straight from these rows, and the old pygmalion
    # shape put the recording TOWN in `voice`. Left alone, `Oslo` and
    # `Bergen` would show up as dict.cc-style speakers to assign. They are
    # a cache, nothing is lost.
    op.execute("DELETE FROM lookup_cache WHERE kind = 'tts'")

    op.create_table(
        "speaker_dialect",
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("speaker", sa.Text(), nullable=False),
        sa.Column("dialect", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("provider", "speaker"),
    )


def downgrade() -> None:
    op.drop_table("speaker_dialect")
