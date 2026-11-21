"""settings.language: the app's language and the language of a member's alerts and pushes (en / zh)

Revision ID: e4c2a9f71b3d
Revises: d1f6b3a8c902
Create Date: 2026-11-20 12:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e4c2a9f71b3d'
down_revision = 'd1f6b3a8c902'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('language', sa.String(length=8), nullable=False, server_default='en'))


def downgrade():
    with op.batch_alter_table('settings', schema=None) as batch_op:
        batch_op.drop_column('language')
