"""add meeting status and approval uniqueness

Revision ID: 0a1b2c3d4e5f
Revises: f7a8b9c0d1e2
Create Date: 2026-05-15 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = '0a1b2c3d4e5f'
down_revision = 'f7a8b9c0d1e2'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('meetings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('status', sa.String(length=20), nullable=False, server_default='draft'))
        batch_op.create_index(batch_op.f('ix_meetings_status'), ['status'], unique=False)

    conn = op.get_bind()
    conn.execute(sa.text("""
        DELETE FROM approvals
        WHERE id IN (
            SELECT id
            FROM (
                SELECT
                    id,
                    ROW_NUMBER() OVER (
                        PARTITION BY audit_id, stage, approver_id
                        ORDER BY created_at ASC, id ASC
                    ) AS rn
                FROM approvals
            ) ranked
            WHERE ranked.rn > 1
        )
    """))

    with op.batch_alter_table('approvals', schema=None) as batch_op:
        batch_op.create_unique_constraint(
            'uq_approvals_audit_stage_approver',
            ['audit_id', 'stage', 'approver_id'],
        )


def downgrade():
    with op.batch_alter_table('approvals', schema=None) as batch_op:
        batch_op.drop_constraint('uq_approvals_audit_stage_approver', type_='unique')

    with op.batch_alter_table('meetings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_meetings_status'))
        batch_op.drop_column('status')
