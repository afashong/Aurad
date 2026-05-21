"""Add agent_execution_stats table

Revision ID: c3d4e5f6a7b8
Revises: a1b2c3d4e5f6
Create Date: 2026-04-21 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c3d4e5f6a7b8'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'agent_execution_stats',
        sa.Column('agent_id',                sa.String(length=64),  nullable=False),
        sa.Column('total_executions',        sa.Integer(),           nullable=False, server_default='0'),
        sa.Column('successful_executions',   sa.Integer(),           nullable=False, server_default='0'),
        sa.Column('total_execution_time_ms', sa.BigInteger(),        nullable=False, server_default='0'),
        sa.Column('avg_confidence',          sa.Float(),             nullable=True),
        sa.Column('trigger_counts',          sa.JSON(),              nullable=False, server_default='{}'),
        sa.Column('last_used_at',            sa.DateTime(),          nullable=True),
        sa.Column('created_at',              sa.DateTime(),          nullable=False),
        sa.Column('updated_at',              sa.DateTime(),          nullable=False),
        sa.PrimaryKeyConstraint('agent_id'),
    )
    with op.batch_alter_table('agent_execution_stats', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_agent_execution_stats_last_used_at'),
            ['last_used_at'],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f('ix_agent_execution_stats_total_executions'),
            ['total_executions'],
            unique=False,
        )


def downgrade():
    with op.batch_alter_table('agent_execution_stats', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_agent_execution_stats_total_executions'))
        batch_op.drop_index(batch_op.f('ix_agent_execution_stats_last_used_at'))
    op.drop_table('agent_execution_stats')
