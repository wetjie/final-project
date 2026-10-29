"""front-view sway per walk (docs/sway-alert-protocol.md)

Revision ID: 5a7e2c91d0b4
Revises: de8f3bf84af5
Create Date: 2026-10-28 22:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5a7e2c91d0b4'
down_revision = 'de8f3bf84af5'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('sway_peak', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('sway_median', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('sway_strides', sa.Integer(), nullable=True))


def downgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.drop_column('sway_strides')
        batch_op.drop_column('sway_median')
        batch_op.drop_column('sway_peak')
