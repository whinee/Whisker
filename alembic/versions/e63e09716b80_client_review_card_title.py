"""client review card title

Revision ID: e63e09716b80
Revises: c4a1f09d2e7b
Create Date: 2026-11-18 09:27:57.268729

"""
from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'e63e09716b80'
down_revision: str | Sequence[str] | None = 'c4a1f09d2e7b'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('client_review_cards', schema=None) as batch_op:
        batch_op.add_column(sa.Column('title', sqlmodel.sql.sqltypes.AutoString(), server_default='', nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('client_review_cards', schema=None) as batch_op:
        batch_op.drop_column('title')
