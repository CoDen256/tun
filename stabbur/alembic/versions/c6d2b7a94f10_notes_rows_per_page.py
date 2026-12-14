"""notes rows per page setting

note-list-filters NL7: Rows per page (25/50/100/200) is an operator
setting stored server-side (D165), so the pager reads the same on every
device rather than a per-browser localStorage value. NULL means the
code-level default (50), same convention as every other scalar here.

Revision ID: c6d2b7a94f10
Revises: a3f9c2d7e1b4
Create Date: 2026-12-14 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c6d2b7a94f10'
down_revision: Union[str, None] = 'a3f9c2d7e1b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('settings', sa.Column('notes_rows_per_page', sa.Integer(), nullable=True))
    op.create_check_constraint(
        'ck_settings_notes_rows_per_page',
        'settings',
        'notes_rows_per_page IS NULL OR notes_rows_per_page IN (25, 50, 100, 200)',
    )


def downgrade() -> None:
    op.drop_constraint('ck_settings_notes_rows_per_page', 'settings', type_='check')
    op.drop_column('settings', 'notes_rows_per_page')
