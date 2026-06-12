"""Harden audit access logs

Revision ID: c7d8e9f0a1b2
Revises: b6c7d8e9f0a1
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa


revision = 'c7d8e9f0a1b2'
down_revision = 'b6c7d8e9f0a1'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('audit_access_logs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('previous_hash', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('entry_hash', sa.String(length=64), nullable=False, server_default='legacy-unsealed'))
        batch_op.create_index(batch_op.f('ix_audit_access_logs_entry_hash'), ['entry_hash'], unique=False)

    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute("""
        CREATE OR REPLACE FUNCTION reject_audit_access_log_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'audit_access_logs is append-only';
        END;
        $$ LANGUAGE plpgsql;
        """)
        op.execute("""
        CREATE TRIGGER audit_access_logs_no_update
        BEFORE UPDATE ON audit_access_logs
        FOR EACH ROW EXECUTE FUNCTION reject_audit_access_log_mutation();
        """)
        op.execute("""
        CREATE TRIGGER audit_access_logs_no_delete
        BEFORE DELETE ON audit_access_logs
        FOR EACH ROW EXECUTE FUNCTION reject_audit_access_log_mutation();
        """)


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute('DROP TRIGGER IF EXISTS audit_access_logs_no_update ON audit_access_logs;')
        op.execute('DROP TRIGGER IF EXISTS audit_access_logs_no_delete ON audit_access_logs;')
        op.execute('DROP FUNCTION IF EXISTS reject_audit_access_log_mutation();')

    with op.batch_alter_table('audit_access_logs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_audit_access_logs_entry_hash'))
        batch_op.drop_column('entry_hash')
        batch_op.drop_column('previous_hash')
