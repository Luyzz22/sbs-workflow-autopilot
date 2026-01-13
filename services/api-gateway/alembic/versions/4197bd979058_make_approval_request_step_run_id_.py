"""make approval_request step_run_id nullable

Revision ID: 4197bd979058
Revises: c46092b257d8
Create Date: 2026-01-13

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "4197bd979058"
down_revision = "c46092b257d8"
branch_labels = None
depends_on = None


def upgrade():
    # allow approvals without step_run_id (run-level approvals)
    op.alter_column("approval_request", "step_run_id", existing_type=sa.dialects.postgresql.UUID(), nullable=True)


def downgrade():
    # WARNING: downgrade requires all rows to have step_run_id set; enforce before downgrading
    op.alter_column("approval_request", "step_run_id", existing_type=sa.dialects.postgresql.UUID(), nullable=False)
