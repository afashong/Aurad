"""Add editable documentation pages

Revision ID: 1a2b3c4d5e6f
Revises: 0a1b2c3d4e5f
Create Date: 2026-05-28 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = '1a2b3c4d5e6f'
down_revision = '0a1b2c3d4e5f'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'documentation_pages',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('slug', sa.String(length=140), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('summary', sa.String(length=500), nullable=True),
        sa.Column('category', sa.String(length=80), nullable=False, server_default='General'),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('is_published', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('display_order', sa.Integer(), nullable=False, server_default='100'),
        sa.Column('created_by', sa.String(length=36), nullable=True),
        sa.Column('updated_by', sa.String(length=36), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.ForeignKeyConstraint(['updated_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    op.create_index('ix_documentation_pages_slug', 'documentation_pages', ['slug'], unique=False)
    op.create_index('ix_documentation_pages_category', 'documentation_pages', ['category'], unique=False)
    op.create_index('ix_documentation_pages_is_published', 'documentation_pages', ['is_published'], unique=False)


def downgrade():
    op.drop_index('ix_documentation_pages_is_published', table_name='documentation_pages')
    op.drop_index('ix_documentation_pages_category', table_name='documentation_pages')
    op.drop_index('ix_documentation_pages_slug', table_name='documentation_pages')
    op.drop_table('documentation_pages')
