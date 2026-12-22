"""devices: camera control from the app (docs/camera-control.md)

Revision ID: b7e3f1c2a9d4
Revises: e4c2a9f71b3d
Create Date: 2026-11-21 12:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7e3f1c2a9d4'
down_revision = 'e4c2a9f71b3d'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('devices', schema=None) as batch_op:
        batch_op.add_column(sa.Column('detection_wanted', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('detection_on', sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column('detection_reported_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('preview_until', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('devices', schema=None) as batch_op:
        batch_op.drop_column('preview_until')
        batch_op.drop_column('detection_reported_at')
        batch_op.drop_column('detection_on')
        batch_op.drop_column('detection_wanted')
