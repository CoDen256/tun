"""ordbokene-sense-splitting: purge ordbokene's cached dictionary answers

The change rewords and regroups every ordbokene `/definitions` and
`/expressions` answer (OS1-OS6). Every other provider's rows are kept.

Runs after the service is already serving (D157). Re-running it is harmless.

Revision ID: d2b7f4a9c1e6
Revises: b4e7d1a95c23
"""

from typing import Sequence, Union

from alembic import op

revision: str = "d2b7f4a9c1e6"
down_revision: Union[str, None] = "b4e7d1a95c23"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM lookup_cache WHERE "
        "kind IN ('definitions', 'expressions') AND provider = 'ordbokene'"
    )


def downgrade() -> None:
    # Nothing to restore: the purged rows are a cache.
    pass
