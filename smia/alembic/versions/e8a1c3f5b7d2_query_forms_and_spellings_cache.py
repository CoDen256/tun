"""query-forms-and-spellings: purge the cache rows the change makes stale

QF1 makes every `/`-joined article (`ei/en`, `en/et`, ...) an article: before
it, `ei/en utfordring` was read as the verb `ei/en` with a particle by EVERY
provider of `/definitions`, `/expressions`, `/tts`, `/ipa` and `/inflections`,
and forvo/filmot `/links` were built from the raw query (article, `å` and
parentheses included). QF2 changes dict.cc's `/definitions` and
`/expressions` (an optional `(med noen/noe)` complement). QF3 (D174) changes
every `/ipa` answer holding a toneless monosyllable. QF4 adds `variants` to
ordbokene `/definitions`.

`lookup_cache` stores only a HASH of the input, so the rows keyed on a
slash-article query cannot be singled out. The purge is therefore scoped by
kind: every kind whose input is a Norwegian headword query. `/translations`
(free text, untouched by this change) is kept. Audio blobs (`tts_audio`) and
the dict.cc recording memo are NOT cache rows and are untouched.

Runs after the service is already serving (D157). Re-running it is harmless.

Revision ID: e8a1c3f5b7d2
Revises: c4e9a2f7d1b3
"""

from typing import Sequence, Union

from alembic import op

revision: str = "e8a1c3f5b7d2"
down_revision: Union[str, None] = "c4e9a2f7d1b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM lookup_cache WHERE kind IN "
        "('definitions', 'expressions', 'tts', 'ipa', 'inflections', 'links')"
    )


def downgrade() -> None:
    # Nothing to restore: the purged rows are a cache.
    pass
