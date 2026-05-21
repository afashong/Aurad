"""Add agent_execution_logs table

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-04-22 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'e5f6a7b8c9d0'
down_revision = 'd4e5f6a7b8c9'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'agent_execution_logs',
        sa.Column('id',                sa.String(36),  nullable=False),
        sa.Column('agent_id',          sa.String(100), nullable=False),
        sa.Column('trigger_type',      sa.String(50),  nullable=True),
        sa.Column('trigger_value',     sa.String(255), nullable=True),
        sa.Column('input_data',        sa.JSON(),      nullable=True),
        sa.Column('output_data',       sa.JSON(),      nullable=True),
        sa.Column('success',           sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('error_message',     sa.Text(),      nullable=True),
        sa.Column('execution_time_ms', sa.Integer(),   nullable=False),
        sa.Column('created_at',        sa.DateTime(),  nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('agent_execution_logs', schema=None) as batch_op:
        batch_op.create_index('ix_ael_agent_id',     ['agent_id'],     unique=False)
        batch_op.create_index('ix_ael_trigger_type', ['trigger_type'], unique=False)
        batch_op.create_index('ix_ael_success',      ['success'],      unique=False)
        batch_op.create_index('ix_ael_created_at',   ['created_at'],   unique=False)


def downgrade():
    with op.batch_alter_table('agent_execution_logs', schema=None) as batch_op:
        batch_op.drop_index('ix_ael_created_at')
        batch_op.drop_index('ix_ael_success')
        batch_op.drop_index('ix_ael_trigger_type')
        batch_op.drop_index('ix_ael_agent_id')
    op.drop_table('agent_execution_logs')
