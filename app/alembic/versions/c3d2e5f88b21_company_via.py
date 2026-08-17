"""company via

Where a company came from. NULL is the seed list or one the user typed in, and both are
fetched by the `ats` source. "yc" came from the Y Combinator hiring feed and is fetched by
`startup_feeds`. Before this column both sources queried every board, so switching the
second one on added no boards and it correctly reported finding nothing new.

Revision ID: c3d2e5f88b21
Revises: b2c1d4e77a10
Create Date: 2026-08-17
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'c3d2e5f88b21'
down_revision = 'b2c1d4e77a10'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Batch mode: SQLite cannot ALTER a column, so alembic rebuilds the table.
    with op.batch_alter_table('companies') as batch:
        batch.add_column(sa.Column('via', sa.String(length=20), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('companies') as batch:
        batch.drop_column('via')
