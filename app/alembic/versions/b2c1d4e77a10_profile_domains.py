"""profile domains

The kinds of company a person has worked in, and the kinds they would rather not. Both
feed the score's domain factor. Neither filters anything.

Revision ID: b2c1d4e77a10
Revises: dfdcff69d446
Create Date: 2026-08-17
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'b2c1d4e77a10'
down_revision = 'dfdcff69d446'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Batch mode: SQLite cannot ALTER a column, so alembic rebuilds the table.
    with op.batch_alter_table('candidate_profile') as batch:
        batch.add_column(sa.Column('domains', sa.JSON(), nullable=False, server_default='[]'))
        batch.add_column(sa.Column('domains_avoid', sa.JSON(), nullable=False, server_default='[]'))


def downgrade() -> None:
    with op.batch_alter_table('candidate_profile') as batch:
        batch.drop_column('domains_avoid')
        batch.drop_column('domains')
