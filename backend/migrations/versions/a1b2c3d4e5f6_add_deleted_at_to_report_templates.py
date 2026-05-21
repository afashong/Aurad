"""Add deleted_at to report_templates

Revision ID: a1b2c3d4e5f6
Revises: 5281622e42e3
Create Date: 2026-04-12 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1b2c3d4e5f6'
down_revision = '5281622e42e3'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('report_templates',
        sa.Column('deleted_at', sa.DateTime(), nullable=True)
    )


def downgrade():
    op.drop_column('report_templates', 'deleted_at')
