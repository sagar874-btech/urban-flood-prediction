"""Separate immutable report inventory, never verified incidents.
Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa
revision='0004'
down_revision='0003'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('groundsource_reports',
        sa.Column('uuid', sa.String(64), primary_key=True),
        sa.Column('start_date',sa.String(10),nullable=False),
        sa.Column('end_date',sa.String(10),nullable=False),
        sa.Column('source_area_km2',sa.Float(),nullable=False),
        sa.Column('ward_matches',sa.Integer(),nullable=False),
        sa.Column('geometry_wkt',sa.Text(),nullable=False))
    op.create_index('ix_groundsource_reports_start_date','groundsource_reports',['start_date'])

def downgrade():
    op.drop_table('groundsource_reports')
