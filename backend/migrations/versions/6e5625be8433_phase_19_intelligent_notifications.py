"""phase 19 intelligent notifications

Revision ID: 6e5625be8433
Revises: b29e2ee787d7
Create Date: 2026-12-27 21:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '6e5625be8433'
down_revision = 'b29e2ee787d7'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.add_column(sa.Column('investigation_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('severity', sa.String(length=24), nullable=False, server_default='Informational'))
        batch_op.add_column(sa.Column('target_url', sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column('dedup_key', sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column('is_dismissed', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.create_index(batch_op.f('ix_notifications_dedup_key'), ['dedup_key'], unique=False)
        batch_op.create_index(batch_op.f('ix_notifications_investigation_id'), ['investigation_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_notifications_severity'), ['severity'], unique=False)
        batch_op.create_foreign_key('fk_notifications_investigation_id', 'investigations', ['investigation_id'], ['id'], ondelete='SET NULL')


def downgrade():
    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.drop_constraint('fk_notifications_investigation_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_notifications_severity'))
        batch_op.drop_index(batch_op.f('ix_notifications_investigation_id'))
        batch_op.drop_index(batch_op.f('ix_notifications_dedup_key'))
        batch_op.drop_column('is_dismissed')
        batch_op.drop_column('dedup_key')
        batch_op.drop_column('target_url')
        batch_op.drop_column('severity')
        batch_op.drop_column('investigation_id')
