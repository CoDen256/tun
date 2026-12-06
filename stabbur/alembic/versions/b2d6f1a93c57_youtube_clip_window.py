"""youtube clip window

ytdlp-client-unification follow-up. One nullable column, bounded 1-30
seconds by a check constraint, exactly as examples_count is. NULL resolves
to the code-level default (5) in settings_store.read_scalars — no backfill
needed.

Revision ID: b2d6f1a93c57
Revises: c81f3a9d4b20
Create Date: 2026-12-07 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'b2d6f1a93c57'
down_revision: Union[str, None] = 'c81f3a9d4b20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('settings', sa.Column('youtube_clip_window_sec', sa.Integer(), nullable=True))
    op.create_check_constraint(
        'ck_settings_youtube_clip_window_sec',
        'settings',
        'youtube_clip_window_sec IS NULL OR youtube_clip_window_sec BETWEEN 1 AND 30',
    )


def downgrade() -> None:
    op.drop_constraint('ck_settings_youtube_clip_window_sec', 'settings', type_='check')
    op.drop_column('settings', 'youtube_clip_window_sec')
