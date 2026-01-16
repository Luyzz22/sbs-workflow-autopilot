"""add connector_credential store

Revision ID: 8a4ba339ede0
Revises: 9902e26da43b
Create Date: 2026-01-16 00:38:16.727460

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '8a4ba339ede0'
down_revision: Union[str, Sequence[str], None] = '9902e26da43b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None




def upgrade() -> None:
    op.create_table(
        "connector_credential",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("connector_key", sa.Text(), nullable=False),
        sa.Column("credential_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("scopes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("principal", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], name="connector_credential_tenant_id_fkey"),
        sa.UniqueConstraint("tenant_id", "connector_key", name="uq_connector_credential_tenant_connector"),
    )
    op.create_index(
        "ix_connector_credential_tenant_connector",
        "connector_credential",
        ["tenant_id", "connector_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_connector_credential_tenant_connector", table_name="connector_credential")
    op.drop_table("connector_credential")
