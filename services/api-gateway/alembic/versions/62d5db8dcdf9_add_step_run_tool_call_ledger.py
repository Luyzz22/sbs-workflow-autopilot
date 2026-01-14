"""add tool_call ledger (step_run already exists)

Revision ID: 62d5db8dcdf9
Revises: 7aaaf7a31ec9
Create Date: 2026-01-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "62d5db8dcdf9"
down_revision = "7aaaf7a31ec9"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "tool_call",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),

        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=False),
            sa.ForeignKey("tenant.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workflow_run_id",
            postgresql.UUID(as_uuid=False),
            sa.ForeignKey("workflow_run.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "step_run_id",
            postgresql.UUID(as_uuid=False),
            sa.ForeignKey("step_run.id", ondelete="CASCADE"),
            nullable=False,
        ),

        sa.Column("tool_name", sa.Text(), nullable=False),
        sa.Column("connector_key", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.Text(), nullable=False),

        sa.Column(
            "request_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "response_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),

        sa.Column("request_sha256", sa.Text(), nullable=False),
        sa.Column("response_sha256", sa.Text(), nullable=True),

        sa.Column("status", sa.Text(), nullable=False),          # created|sent|succeeded|failed|retrying
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
    )

    op.create_index("ix_tool_call_by_step", "tool_call", ["tenant_id", "step_run_id", "created_at"])
    op.create_index("uq_tool_call_idempotency", "tool_call", ["tenant_id", "idempotency_key"], unique=True)
    op.create_index("ix_tool_call_by_run", "tool_call", ["tenant_id", "workflow_run_id", "created_at"])


def downgrade():
    op.drop_index("ix_tool_call_by_run", table_name="tool_call")
    op.drop_index("uq_tool_call_idempotency", table_name="tool_call")
    op.drop_index("ix_tool_call_by_step", table_name="tool_call")
    op.drop_table("tool_call")
