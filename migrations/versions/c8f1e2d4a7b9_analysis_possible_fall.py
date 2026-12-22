"""gait_analyses.fall_at_s / fall_reason: the experimental possible-fall result (owner's decision, 30 Nov 2026)

Revision ID: c8f1e2d4a7b9
Revises: a9d2c7e4f1b6
Create Date: 2026-11-30 06:30:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c8f1e2d4a7b9'
down_revision = 'a9d2c7e4f1b6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('fall_at_s', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('fall_reason', sa.String(length=120), nullable=True))


def downgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.drop_column('fall_reason')
        batch_op.drop_column('fall_at_s')
