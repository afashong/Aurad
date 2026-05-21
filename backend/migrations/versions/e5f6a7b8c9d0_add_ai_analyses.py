"""Add ai_analyses table

Revision ID: e5f6a7b8c9d1
Revises: e5f6a7b8c9d0
Create Date: 2026-04-22 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'e5f6a7b8c9d1'
down_revision = 'e5f6a7b8c9d0'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'ai_analyses',
        sa.Column('id',                sa.String(36),  nullable=False),
        sa.Column('document_id',       sa.String(36),  nullable=False),
        sa.Column('audit_id',          sa.String(36),  nullable=True),
        sa.Column('finding_id',        sa.String(36),  nullable=True),
        sa.Column('agent_id',          sa.String(100), nullable=False),
        sa.Column('agent_name',        sa.String(255), nullable=False),
        sa.Column('agent_version',     sa.String(20),  nullable=True),
        sa.Column('analysis_text',     sa.Text(),      nullable=False),
        sa.Column('confidence_score',  sa.Float(),     nullable=True),
        sa.Column('execution_time_ms', sa.Integer(),   nullable=True),
        sa.Column('metadata',          sa.JSON(),      nullable=True),
        sa.Column('created_at',        sa.DateTime(),  nullable=False,
                  server_default=sa.text('NOW()')),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'],
                                name='fk_ai_analyses_document_id'),
        sa.ForeignKeyConstraint(['audit_id'],    ['audits.id'],
                                name='fk_ai_analyses_audit_id'),
        sa.ForeignKeyConstraint(['finding_id'],  ['findings.id'],
                                name='fk_ai_analyses_finding_id'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('ai_analyses', schema=None) as batch_op:
        batch_op.create_index('ix_ai_analyses_document_id',      ['document_id'],      unique=False)
        batch_op.create_index('ix_ai_analyses_audit_id',         ['audit_id'],         unique=False)
        batch_op.create_index('ix_ai_analyses_agent_id',         ['agent_id'],         unique=False)
        batch_op.create_index('ix_ai_analyses_confidence_score', ['confidence_score'], unique=False)
        batch_op.create_index('ix_ai_analyses_created_at',       ['created_at'],       unique=False)


def downgrade():
    with op.batch_alter_table('ai_analyses', schema=None) as batch_op:
        batch_op.drop_index('ix_ai_analyses_created_at')
        batch_op.drop_index('ix_ai_analyses_confidence_score')
        batch_op.drop_index('ix_ai_analyses_agent_id')
        batch_op.drop_index('ix_ai_analyses_audit_id')
        batch_op.drop_index('ix_ai_analyses_document_id')
    op.drop_table('ai_analyses')
