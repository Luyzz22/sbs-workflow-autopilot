"""missing revision placeholder (history gap repair)

Revision ID: 7aaaf7a31ec9
Revises: c46092b257d8
Create Date: 2026-01-14

Enterprise note:
This is an audit-safe, no-op placeholder migration to repair a missing Alembic
revision referenced by downstream migrations. It intentionally performs no
schema changes.
"""

from __future__ import annotations

from alembic import op  # noqa: F401
import sqlalchemy as sa  # noqa: F401

# revision identifiers, used by Alembic.
revision = "7aaaf7a31ec9"
down_revision = "c46092b257d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # no-op (placeholder)
    pass


def downgrade() -> None:
    # no-op (placeholder)
    pass
