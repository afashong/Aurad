"""Add user erasure timestamp

Revision ID: f7a8b9c0d1e2
Revises: f6a7b8c9d0e1
Create Date: 2026-05-13 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'f7a8b9c0d1e2'
down_revision = 'f6a7b8c9d0e1'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('erased_at', sa.DateTime(), nullable=True))
    op.create_index('ix_users_erased_at', 'users', ['erased_at'], unique=False)


def downgrade():
    op.drop_index('ix_users_erased_at', table_name='users')
    op.drop_column('users', 'erased_at')
