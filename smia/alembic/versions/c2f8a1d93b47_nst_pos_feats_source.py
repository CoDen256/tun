"""nst lexicon gains pos, feats and source; nst_dialect gains pos and feats

smia-provider-unification P5.1: the NST lexica carry a part of speech and a
morphological feature string per row, and they decide the toneme of
homographs (`lyse`, `tømmer`, `kokken`). They were dropped at import; now
they are stored, and the `/ipa` candidate's `pos` list is read off them.

`source` tells the three standard-register sources apart — `main` (the
original NOFABET lexicon), `newwords` (`newwords_2022.csv`) and `alt` (the
`.pron` file's alternative transcriptions) — because P2 orders a main
pronunciation before an alternative one inside a dialect.

Revision ID: c2f8a1d93b47
Revises: a9c4e7b21d08
"""

from alembic import op
import sqlalchemy as sa

revision = "c2f8a1d93b47"
down_revision = "a9c4e7b21d08"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("nst_lexicon", sa.Column("pos", sa.Text(), nullable=False, server_default=""))
    op.add_column("nst_lexicon", sa.Column("feats", sa.Text(), nullable=False, server_default=""))
    op.add_column("nst_lexicon", sa.Column("source", sa.Text(), nullable=False, server_default="main"))
    op.add_column("nst_dialect", sa.Column("pos", sa.Text(), nullable=False, server_default=""))
    op.add_column("nst_dialect", sa.Column("feats", sa.Text(), nullable=False, server_default=""))
    op.create_index("ix_nst_lexicon_wordform", "nst_lexicon", ["wordform"], if_not_exists=True)
    op.create_index("ix_nst_dialect_wordform", "nst_dialect", ["wordform"], if_not_exists=True)


def downgrade() -> None:
    op.drop_index("ix_nst_dialect_wordform", table_name="nst_dialect", if_exists=True)
    op.drop_index("ix_nst_lexicon_wordform", table_name="nst_lexicon", if_exists=True)
    op.drop_column("nst_dialect", "feats")
    op.drop_column("nst_dialect", "pos")
    op.drop_column("nst_lexicon", "source")
    op.drop_column("nst_lexicon", "feats")
    op.drop_column("nst_lexicon", "pos")
