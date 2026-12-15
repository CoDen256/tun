"""notes variants (alternative spellings)

notes-additional-features NA5 / D175: a word note holds alternative
spellings as `variants: [{headword, inflections}]`, a JSONB list defaulting
to empty. The column is added empty — no existing note has a variant — and
the downgrade drops it (nothing but variants lives there).

Revision ID: e4b8d2f6a913
Revises: c6d2b7a94f10
Create Date: 2026-12-15 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'e4b8d2f6a913'
down_revision: Union[str, None] = 'c6d2b7a94f10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'notes',
        sa.Column('variants', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='[]'),
    )


def downgrade() -> None:
    op.drop_column('notes', 'variants')
