"""corpus_sentence gains translation and tags; corpus_collocation

smia-provider-unification T1/T2 and Z3.

- Tatoeba publishes nob→eng links, the linked English sentences and
  sentence tags for the same ids the `nob_sentences` export holds. 75% of
  the Norwegian sentences have an English version; `idiom`/`proverb` tags
  make a sentence an `expression` candidate. Both are per-sentence facts,
  so they are columns on `corpus_sentence`.
- Leipzig's `co_n` is adjacent-word collocations with a significance
  score — `stille opp`, `stille seg`, `krav om`. They become `expression`
  candidates, so they need a table of their own.

Revision ID: a3e8d71c9f26
Revises: f7c4b02e5d19
"""

from alembic import op
import sqlalchemy as sa

revision = "a3e8d71c9f26"
down_revision = "f7c4b02e5d19"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("corpus_sentence", sa.Column("translation", sa.Text(), nullable=True))
    op.add_column("corpus_sentence", sa.Column("tags", sa.Text(), nullable=True))
    op.create_table(
        "corpus_collocation",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("corpus", sa.Text(), nullable=False),
        sa.Column("word_a", sa.Text(), nullable=False),
        sa.Column("word_b", sa.Text(), nullable=False),
        sa.Column("freq", sa.Integer(), nullable=False),
        sa.Column("significance", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_corpus_collocation_word_a", "corpus_collocation", ["word_a"])
    op.create_index("ix_corpus_collocation_word_b", "corpus_collocation", ["word_b"])


def downgrade() -> None:
    op.drop_table("corpus_collocation")
    op.drop_column("corpus_sentence", "tags")
    op.drop_column("corpus_sentence", "translation")
