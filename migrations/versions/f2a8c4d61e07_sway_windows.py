"""front-view 1 s sway windows per walk for the personal sway anomaly score (docs/sway-anomaly-protocol.md)

Revision ID: f2a8c4d61e07
Revises: e5c1b7a93d20
Create Date: 2026-11-06 20:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f2a8c4d61e07'
down_revision = 'e5c1b7a93d20'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('sway_windows', sa.JSON(), nullable=True))


def downgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.drop_column('sway_windows')
