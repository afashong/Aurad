"""Add agent_analysis_results table

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-04-22 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'd4e5f6a7b8c9'
down_revision = 'c3d4e5f6a7b8'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'agent_analysis_results',
        sa.Column('id',               sa.String(36),  nullable=False),
        sa.Column('agent_id',         sa.String(64),  nullable=False),
        sa.Column('agent_name',       sa.String(128), nullable=True),
        sa.Column('trigger_type',     sa.String(50),  nullable=False),
        sa.Column('trigger_id',       sa.String(36),  nullable=False),
        sa.Column('audit_id',         sa.String(36),  nullable=True),
        sa.Column('success',          sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('execution_time_ms',sa.Integer(),   nullable=True),
        sa.Column('confidence_score', sa.Float(),     nullable=True),
        sa.Column('error_message',    sa.Text(),      nullable=True),
        sa.Column('context_summary',  sa.Text(),      nullable=True),
        sa.Column('response_raw',     sa.Text(),      nullable=True),
        sa.Column('response_parsed',  sa.JSON(),      nullable=True),
        sa.Column('created_at',       sa.DateTime(),  nullable=False),
        sa.ForeignKeyConstraint(['audit_id'], ['audits.id'], name='fk_aar_audit_id'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('agent_analysis_results', schema=None) as batch_op:
        batch_op.create_index('ix_aar_agent_id',     ['agent_id'],     unique=False)
        batch_op.create_index('ix_aar_trigger_type', ['trigger_type'], unique=False)
        batch_op.create_index('ix_aar_trigger_id',   ['trigger_id'],   unique=False)
        batch_op.create_index('ix_aar_audit_id',     ['audit_id'],     unique=False)


def downgrade():
    with op.batch_alter_table('agent_analysis_results', schema=None) as batch_op:
        batch_op.drop_index('ix_aar_audit_id')
        batch_op.drop_index('ix_aar_trigger_id')
        batch_op.drop_index('ix_aar_trigger_type')
        batch_op.drop_index('ix_aar_agent_id')
    op.drop_table('agent_analysis_results')
