"""Add pending TOTP secret column

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d1
Create Date: 2026-05-12 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'f6a7b8c9d0e1'
down_revision = 'e5f6a7b8c9d1'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'users',
        sa.Column('totp_pending_secret', sa.String(length=255), nullable=True),
    )


def downgrade():
    op.drop_column('users', 'totp_pending_secret')
