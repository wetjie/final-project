"""camera placement date per device: per-walk baselines start again after a move (docs/sway-anomaly-protocol.md)

Revision ID: a7d3e9b25c14
Revises: f2a8c4d61e07
Create Date: 2026-11-06 21:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a7d3e9b25c14'
down_revision = 'f2a8c4d61e07'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('devices', schema=None) as batch_op:
        batch_op.add_column(sa.Column('placed_at', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('devices', schema=None) as batch_op:
        batch_op.drop_column('placed_at')
