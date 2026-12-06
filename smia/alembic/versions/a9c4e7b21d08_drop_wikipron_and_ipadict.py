"""drop the wikipron and ipadict /ipa tables

smia-provider-unification P7/P8: both providers are dropped from `/ipa`.

wikipron scrapes the same Wiktionary pronunciation sections kaikki carries,
from an older snapshot and with the stress marks lost — 2,723 of its 2,726
words are in kaikki, and NST holds the other three. ipa-dict/nb has no tone,
no PoS and no dialect, collapses phrase word boundaries, and 87% of it is in
NST.

The `/ipa` provider set after this migration is exactly `nst` and `kaikki`.

Revision ID: a9c4e7b21d08
Revises: f3c9a7e2b815
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "a9c4e7b21d08"
down_revision = "f3c9a7e2b815"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("wikipron_entry")
    op.drop_table("ipa_dict_entry")


def downgrade() -> None:
    # Re-created empty. Both tables were derived from a tracked file;
    # ipa-dict's (`providers/open-dict/nb.txt`) is deleted by this change,
    # so a downgrade restores the schema, not the rows.
    op.create_table(
        "ipa_dict_entry",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("wordform", sa.Text(), nullable=False),
        sa.Column("ipa", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "wikipron_entry",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("wordform", sa.Text(), nullable=False),
        sa.Column("ipa", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
