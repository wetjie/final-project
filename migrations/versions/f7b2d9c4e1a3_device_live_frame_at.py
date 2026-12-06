"""devices.live_frame_at: the last live frame, so "recording" is measured (docs/app-issues.md U53, 7 Dec 2026)

Revision ID: f7b2d9c4e1a3
Revises: c8f1e2d4a7b9
Create Date: 2026-12-07 02:40:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f7b2d9c4e1a3'
down_revision = 'c8f1e2d4a7b9'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('devices', schema=None) as batch_op:
        batch_op.add_column(sa.Column('live_frame_at', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('devices', schema=None) as batch_op:
        batch_op.drop_column('live_frame_at')
