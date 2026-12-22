"""push_tokens: phones that receive a family member's push notifications (Firebase Cloud Messaging)

Revision ID: d1f6b3a8c902
Revises: a7d3e9b25c14
Create Date: 2026-11-15 12:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd1f6b3a8c902'
down_revision = 'a7d3e9b25c14'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'push_tokens',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('family_member_id', sa.String(length=36), nullable=False),
        sa.Column('token', sa.String(length=512), nullable=False),
        sa.Column('platform', sa.String(length=16), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['family_member_id'], ['family_members.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token'),
    )
    with op.batch_alter_table('push_tokens', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_push_tokens_family_member_id'), ['family_member_id'], unique=False)


def downgrade():
    with op.batch_alter_table('push_tokens', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_push_tokens_family_member_id'))
    op.drop_table('push_tokens')
