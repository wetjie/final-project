"""settings.alert_sway / alert_walking / alert_camera: push each kind of alert or not (docs/app-issues.md U48)

Revision ID: a9d2c7e4f1b6
Revises: b7e3f1c2a9d4
Create Date: 2026-11-29 23:30:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a9d2c7e4f1b6'
down_revision = 'b7e3f1c2a9d4'
branch_labels = None
depends_on = None

KINDS = ('alert_sway', 'alert_walking', 'alert_camera')


def upgrade():
    with op.batch_alter_table('settings', schema=None) as batch_op:
        for name in KINDS:
            batch_op.add_column(sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade():
    with op.batch_alter_table('settings', schema=None) as batch_op:
        for name in reversed(KINDS):
            batch_op.drop_column(name)
