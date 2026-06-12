"""Add email_delivery_logs table

Revision ID: d8e9f0a1b2c3
Revises: c7d8e9f0a1b2
Create Date: 2026-06-12
"""
from alembic import op
import sqlalchemy as sa


revision = 'd8e9f0a1b2c3'
down_revision = 'c7d8e9f0a1b2'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'email_delivery_logs',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('to_email', sa.JSON(), nullable=False),
        sa.Column('cc', sa.JSON(), nullable=True),
        sa.Column('bcc', sa.JSON(), nullable=True),
        sa.Column('subject', sa.String(length=500), nullable=False),
        sa.Column('html_body', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False),
        sa.Column('next_retry_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('delivered_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('email_delivery_logs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_email_delivery_logs_next_retry_at'), ['next_retry_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_email_delivery_logs_status'), ['status'], unique=False)


def downgrade():
    with op.batch_alter_table('email_delivery_logs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_email_delivery_logs_status'))
        batch_op.drop_index(batch_op.f('ix_email_delivery_logs_next_retry_at'))
    op.drop_table('email_delivery_logs')
