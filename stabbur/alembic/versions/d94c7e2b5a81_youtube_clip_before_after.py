"""youtube clip before/after, not symmetrical

ytdlp-client-unification follow-up, replacing the single symmetrical
youtube_clip_window_sec (introduced moments earlier in the same line of
work, not yet in wide use) with two independent values: operator feedback
that a word doesn't necessarily sit symmetrically around where a given
source's timecode marks it. Both nullable, bounded 1-30 exactly as the
column they replace was.

Revision ID: d94c7e2b5a81
Revises: b2d6f1a93c57
Create Date: 2026-12-07 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'd94c7e2b5a81'
down_revision: Union[str, None] = 'b2d6f1a93c57'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint('ck_settings_youtube_clip_window_sec', 'settings', type_='check')
    op.drop_column('settings', 'youtube_clip_window_sec')
    op.add_column('settings', sa.Column('youtube_clip_before_sec', sa.Integer(), nullable=True))
    op.add_column('settings', sa.Column('youtube_clip_after_sec', sa.Integer(), nullable=True))
    op.create_check_constraint(
        'ck_settings_youtube_clip_before_sec',
        'settings',
        'youtube_clip_before_sec IS NULL OR youtube_clip_before_sec BETWEEN 1 AND 30',
    )
    op.create_check_constraint(
        'ck_settings_youtube_clip_after_sec',
        'settings',
        'youtube_clip_after_sec IS NULL OR youtube_clip_after_sec BETWEEN 1 AND 30',
    )


def downgrade() -> None:
    op.drop_constraint('ck_settings_youtube_clip_after_sec', 'settings', type_='check')
    op.drop_constraint('ck_settings_youtube_clip_before_sec', 'settings', type_='check')
    op.drop_column('settings', 'youtube_clip_after_sec')
    op.drop_column('settings', 'youtube_clip_before_sec')
    op.add_column('settings', sa.Column('youtube_clip_window_sec', sa.Integer(), nullable=True))
    op.create_check_constraint(
        'ck_settings_youtube_clip_window_sec',
        'settings',
        'youtube_clip_window_sec IS NULL OR youtube_clip_window_sec BETWEEN 1 AND 30',
    )
