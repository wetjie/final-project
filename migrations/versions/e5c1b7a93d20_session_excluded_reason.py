"""walks left out of day values and personal baselines, with the reason

Revision ID: e5c1b7a93d20
Revises: b3d9e1f47a20
Create Date: 2026-11-06 15:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e5c1b7a93d20'
down_revision = 'b3d9e1f47a20'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('monitoring_sessions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('excluded_reason', sa.String(length=200), nullable=True))


def downgrade():
    with op.batch_alter_table('monitoring_sessions', schema=None) as batch_op:
        batch_op.drop_column('excluded_reason')
