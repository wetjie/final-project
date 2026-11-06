"""front-view steady stride durations per walk (docs/front-older-protocol.md)

Revision ID: b3d9e1f47a20
Revises: 5a7e2c91d0b4
Create Date: 2026-11-02 02:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b3d9e1f47a20'
down_revision = '5a7e2c91d0b4'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('steady_strides', sa.JSON(), nullable=True))


def downgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.drop_column('steady_strides')
