"""kaikki_entry gains senses and form_of

Two things the dump holds that the import threw away, and that
smia-provider-unification needs:

- `form_of` — kaikki files `lita`, `hus` (verb) and one of the two `bok`
  nouns as FORMS of another word ("feminine singular of liten",
  "imperative of huse", "alternative form of bøk"). `/inflections` must
  redirect those to their lemma (IF7) instead of offering `hus` as a verb
  infinitive. Only set when EVERY sense of the entry is a form-of sense,
  so a word that is both a lemma and a form keeps its lemma senses.
- `senses` — `[{glosses, examples}]`, the sense an example sits under.
  `/examples` reports that sense's English gloss (K5), which the flat
  `examples` column cannot express.

`examples` stays as it is: the flat list every current reader uses.

Revision ID: d5b19f3c0a26
Revises: c2f8a1d93b47
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "d5b19f3c0a26"
down_revision = "c2f8a1d93b47"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("kaikki_entry", sa.Column("form_of", sa.Text(), nullable=True))
    op.add_column(
        "kaikki_entry",
        sa.Column("senses", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
    )
    op.create_index("ix_kaikki_entry_word", "kaikki_entry", ["word"], if_not_exists=True)


def downgrade() -> None:
    op.drop_index("ix_kaikki_entry_word", table_name="kaikki_entry", if_exists=True)
    op.drop_column("kaikki_entry", "senses")
    op.drop_column("kaikki_entry", "form_of")
