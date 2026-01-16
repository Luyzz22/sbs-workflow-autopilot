"""drop redundant connector_credential unique index

Revision ID: 656f80ed3c67
Revises: 8a4ba339ede0
Create Date: 2026-01-16 00:59:42.134637

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '656f80ed3c67'
down_revision: Union[str, Sequence[str], None] = '8a4ba339ede0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Redundant to UNIQUE constraint uq_connector_credential_tenant_connector
    op.execute("DROP INDEX IF EXISTS public.ix_connector_credential_tenant_connector")


def downgrade() -> None:
    """Downgrade schema."""
    # Restore prior state (even though redundant)
    op.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS ix_connector_credential_tenant_connector
        ON public.connector_credential (tenant_id, connector_key)
    """)
