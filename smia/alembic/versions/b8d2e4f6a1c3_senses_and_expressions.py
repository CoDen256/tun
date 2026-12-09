"""senses-and-expressions: drop the corpus tables, kaikki_example; add
kaikki_entry.derived; purge the retired cache rows

`senses-and-expressions` SE1/SE13 (operator-approved removal, 2026-12-09):

- `corpus_sentence` and `corpus_collocation` backed only the `tatoeba` and
  `leipzig` `/examples` providers, which are removed with the kind. The data
  is reproducible from the upstream downloads.
- `kaikki_example` was a DERIVED table (rebuilt from `kaikki_entry.senses` by
  `import_kaikki_examples`) that existed for `/examples`' full-text search.
  Its repairs now run in `import_kaikki` and land in `kaikki_entry.senses`.
- `kaikki_entry.derived` holds the entry's derived terms (SE12). Empty until
  `import_kaikki` is re-run; bootstrap re-runs it when it finds the column
  empty everywhere.
- Every `/examples` and pre-change `/definitions` lookup-cache row is
  deleted. The new `/definitions` rows are key-versioned anyway (`v: 2`),
  so this only reclaims dead rows — the cache is disposable.

Revision ID: b8d2e4f6a1c3
Revises: c2f8a41d7b03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR

revision: str = "b8d2e4f6a1c3"
down_revision: Union[str, None] = "c2f8a41d7b03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DELETE FROM lookup_cache WHERE kind IN ('examples', 'definitions')")
    op.execute("DELETE FROM provider_health WHERE kind = 'examples'")

    op.execute("DROP TABLE IF EXISTS corpus_collocation")
    op.execute("DROP TABLE IF EXISTS corpus_sentence")
    op.execute("DROP TABLE IF EXISTS kaikki_example")

    op.add_column(
        "kaikki_entry",
        sa.Column("derived", JSONB(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    # Structure only: the dropped rows are not restored (re-import them).
    #
    # `kaikki_entry.senses` holds the SE11 shape after this revision, which
    # the pre-change `import_kaikki_examples`/`/examples` code cannot read.
    # The old bootstrap re-imports `kaikki_entry` only when the table is
    # EMPTY, so it is emptied here: the previous code then refills it in its
    # own shape on the next boot (and derives `kaikki_example` from it).
    op.execute("TRUNCATE kaikki_entry")
    op.drop_column("kaikki_entry", "derived")
    op.create_table(
        "corpus_sentence",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("corpus", sa.Text(), nullable=False),
        sa.Column("ext_id", sa.Text(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("tsv", TSVECTOR(), nullable=True),
        sa.Column("translation", sa.Text(), nullable=True),
        sa.Column("tags", sa.Text(), nullable=True),
    )
    op.create_index("ix_corpus_sentence_corpus", "corpus_sentence", ["corpus"])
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
