"""template structure

The uploaded CV as a document: its sections in order, and inside experience each
company, job title and date range. Before this, the only thing kept from somebody's own
CV was the list of heading names, so a generated page had their name, a contact line, one
heading and a pile of bullets. Their employers, dates, education and skills were all in
the file we had already read, and none of it reached the page.

Revision ID: e4f3a6b99c42
Revises: c3d2e5f88b21
Create Date: 2026-08-17
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'e4f3a6b99c42'
down_revision = 'c3d2e5f88b21'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Batch mode: SQLite cannot ALTER a column, so alembic rebuilds the table.
    with op.batch_alter_table('resume_templates') as batch:
        batch.add_column(sa.Column('structure', sa.JSON(), nullable=True))
    # Existing uploads are left empty on purpose. The structure is read on the next CV
    # build, from raw_text, which is already on the row.


def downgrade() -> None:
    with op.batch_alter_table('resume_templates') as batch:
        batch.drop_column('structure')
