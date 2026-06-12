"""Add login_otps table

Revision ID: b6c7d8e9f0a1
Revises: d4e5f6a7b8c9
Create Date: 2026-06-11 19:10:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'b6c7d8e9f0a1'
down_revision = '1a2b3c4d5e6f'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'login_otps',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('code_hash', sa.String(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True),
        sa.Column('verified_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('login_otps', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_login_otps_email'), ['email'], unique=False)
        batch_op.create_index(batch_op.f('ix_login_otps_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_login_otps_used_at'), ['used_at'], unique=False)


def downgrade():
    with op.batch_alter_table('login_otps', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_login_otps_used_at'))
        batch_op.drop_index(batch_op.f('ix_login_otps_expires_at'))
        batch_op.drop_index(batch_op.f('ix_login_otps_email'))
    op.drop_table('login_otps')
