"""dictionary-adapter-afterfixes: purge the stale dict.cc cache rows

`dictionary-adapter-afterfixes` (AF1-AF4) changes what dict.cc answers on
`/definitions` and `/expressions`: German case labels (`Akk.`, `+Dat.`) are
dropped, an expression's trailing object slot moves into its item's
`complement`, the gloss word cap is gone, and the complement rule reads a
closed preposition list with an optional parenthesised group. Rows cached
before the change describe the old shape and would be served forever, so
they are deleted.

dict.cc `/tts` is NOT purged: its `senses` come from the Norwegian side of
an entry only, and no Norwegian-side term in either dump carries a case
label, so its output does not change.

Scoped to exactly the affected (kind, provider) pairs, as `a7d3c5e9f2b4`
was. Runs after the service is already serving (D157).

Revision ID: c4e9a2f7d1b3
Revises: a7d3c5e9f2b4
"""

from typing import Sequence, Union

from alembic import op

revision: str = "c4e9a2f7d1b3"
down_revision: Union[str, None] = "a7d3c5e9f2b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM lookup_cache WHERE "
        "kind IN ('definitions', 'expressions') "
        "AND provider IN ('dictcc_api', 'dictcc_static')"
    )


def downgrade() -> None:
    # Nothing to restore: the purged rows are a cache.
    pass
