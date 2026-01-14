"""merge heads 4197bd979058 + 62d5db8dcdf9

Revision ID: 9902e26da43b
Revises: 4197bd979058, 62d5db8dcdf9
Create Date: 2026-01-14 22:07:19.359709

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9902e26da43b'
down_revision: Union[str, Sequence[str], None] = ('4197bd979058', '62d5db8dcdf9')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
