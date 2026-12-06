"""kaikki_example: one searchable row per kaikki example (K1-K5)

`/examples` for kaikki had exactly one source — the examples filed under
an exact headword match, so `mannen` returned nothing. It now has two:
the queried word's lemma(s) own list, and a FULL-TEXT search over every
kaikki example text. The second needs an index, which a jsonb column
cannot provide.

Revision ID: f7c4b02e5d19
Revises: e1a6c84f2b73
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import TSVECTOR

revision = "f7c4b02e5d19"
down_revision = "e1a6c84f2b73"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kaikki_example",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("word", sa.Text(), nullable=False),
        sa.Column("pos", sa.Text(), nullable=False),
        sa.Column("example", sa.Text(), nullable=False),
        sa.Column("translation", sa.Text(), nullable=True),
        sa.Column("sense", sa.Text(), nullable=True),
        sa.Column("kind", sa.Text(), nullable=False, server_default="example"),
        sa.Column("tsv", TSVECTOR(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_kaikki_example_word", "kaikki_example", ["word"])
    op.create_index(
        "ix_kaikki_example_tsv", "kaikki_example", ["tsv"], postgresql_using="gin"
    )


def downgrade() -> None:
    op.drop_table("kaikki_example")
