"""alerts and notifications (M8)

The notifications table was never written to before M8 (no alert logic existed),
so it is recreated with the M8 columns instead of altered.

Revision ID: c4e1a9d2b7f3
Revises: 8cc863f8797a
Create Date: 2026-10-23 12:00:00

"""
from alembic import op
import sqlalchemy as sa


revision = 'c4e1a9d2b7f3'
down_revision = '8cc863f8797a'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('monitoring_sessions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('alerts_checked_at', sa.DateTime(), nullable=True))

    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_notifications_created_at'))
        batch_op.drop_index(batch_op.f('ix_notifications_family_member_id'))
    op.drop_table('notifications')
    op.create_table('notifications',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('family_member_id', sa.String(length=36), nullable=False),
    sa.Column('elderly_id', sa.String(length=36), nullable=True),
    sa.Column('session_id', sa.String(length=36), nullable=True),
    sa.Column('alert_type', sa.String(length=32), nullable=False),
    sa.Column('message', sa.String(length=1000), nullable=False),
    sa.Column('details', sa.JSON(), nullable=False),
    sa.Column('dedup_key', sa.String(length=160), nullable=False),
    sa.Column('is_simulated', sa.Boolean(), nullable=False),
    sa.Column('push_status', sa.String(length=16), nullable=False),
    sa.Column('push_attempts', sa.Integer(), nullable=False),
    sa.Column('sent_at', sa.DateTime(), nullable=True),
    sa.Column('is_read', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['family_member_id'], ['family_members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['elderly_id'], ['elderly_users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['session_id'], ['monitoring_sessions.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('family_member_id', 'dedup_key')
    )
    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_notifications_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_notifications_family_member_id'), ['family_member_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_notifications_elderly_id'), ['elderly_id'], unique=False)


def downgrade():
    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_notifications_elderly_id'))
        batch_op.drop_index(batch_op.f('ix_notifications_family_member_id'))
        batch_op.drop_index(batch_op.f('ix_notifications_created_at'))
    op.drop_table('notifications')
    op.create_table('notifications',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('family_member_id', sa.String(length=36), nullable=False),
    sa.Column('session_id', sa.String(length=36), nullable=True),
    sa.Column('alert_type', sa.String(length=32), nullable=False),
    sa.Column('message', sa.String(length=500), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('is_read', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['family_member_id'], ['family_members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['session_id'], ['monitoring_sessions.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_notifications_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_notifications_family_member_id'), ['family_member_id'], unique=False)

    with op.batch_alter_table('monitoring_sessions', schema=None) as batch_op:
        batch_op.drop_column('alerts_checked_at')
