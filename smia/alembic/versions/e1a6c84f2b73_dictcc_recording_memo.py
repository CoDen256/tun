"""dictcc_recording: the rec_id -> sha256 memo (DT3)

dict.cc serves two differently-encoded copies of one recording, so the
content hash is not a stable identity for it. This table remembers which
hash a recording id was first stored under, so one take keeps one hash
forever and stabbur never stores the same recording twice.

Revision ID: e1a6c84f2b73
Revises: d5b19f3c0a26
"""

from alembic import op
import sqlalchemy as sa

revision = "e1a6c84f2b73"
down_revision = "d5b19f3c0a26"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dictcc_recording",
        sa.Column("rec_id", sa.Text(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("rec_id"),
    )


def downgrade() -> None:
    op.drop_table("dictcc_recording")
