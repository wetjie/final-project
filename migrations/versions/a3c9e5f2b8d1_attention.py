"""gait_analyses.attention and day_assessments.attention: yellow walks and days (docs/yellow-walk-plan.md, 7 Dec 2026)

Revision ID: a3c9e5f2b8d1
Revises: f7b2d9c4e1a3
Create Date: 2026-12-07 05:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a3c9e5f2b8d1'
down_revision = 'f7b2d9c4e1a3'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('attention', sa.JSON(), nullable=True))
    with op.batch_alter_table('day_assessments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('attention', sa.JSON(), nullable=True))


def downgrade():
    with op.batch_alter_table('day_assessments', schema=None) as batch_op:
        batch_op.drop_column('attention')
    with op.batch_alter_table('gait_analyses', schema=None) as batch_op:
        batch_op.drop_column('attention')
