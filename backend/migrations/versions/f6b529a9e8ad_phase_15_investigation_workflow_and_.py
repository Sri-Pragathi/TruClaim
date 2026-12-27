"""phase 15 investigation workflow and evidence management

Revision ID: f6b529a9e8ad
Revises: c924e9c04f0d
Create Date: 2026-12-27 18:02:34.666417

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f6b529a9e8ad'
down_revision = 'c924e9c04f0d'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('evidence_records', schema=None) as batch_op:
        batch_op.add_column(sa.Column('evidence_status', sa.String(length=24), nullable=False, server_default='collected'))
        batch_op.add_column(sa.Column('sha256_hash', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('file_path', sa.String(length=512), nullable=True))
        batch_op.add_column(sa.Column('mime_type', sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column('file_size_bytes', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('version', sa.Integer(), nullable=False, server_default='1'))
        batch_op.add_column(sa.Column('parent_evidence_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('reviewed_by_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('review_note', sa.Text(), nullable=True))
        batch_op.create_index(batch_op.f('ix_evidence_records_evidence_status'), ['evidence_status'], unique=False)
        batch_op.create_index(batch_op.f('ix_evidence_records_sha256_hash'), ['sha256_hash'], unique=False)
        batch_op.create_foreign_key('fk_evidence_records_reviewed_by_id', 'users', ['reviewed_by_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_evidence_records_parent_evidence_id', 'evidence_records', ['parent_evidence_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('investigation_activities', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_system_generated', sa.Boolean(), nullable=False, server_default=sa.false()))

    with op.batch_alter_table('investigation_assignments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('reason', sa.Text(), nullable=True))

    with op.batch_alter_table('investigation_findings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('title', sa.String(length=200), nullable=False, server_default='Investigation Finding'))
        batch_op.add_column(sa.Column('severity', sa.String(length=16), nullable=False, server_default='Medium'))
        batch_op.add_column(sa.Column('finding_status', sa.String(length=24), nullable=False, server_default='draft'))
        batch_op.add_column(sa.Column('supporting_evidence_ids_json', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('related_signal_ids_json', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('review_reason', sa.Text(), nullable=True))
        batch_op.create_index(batch_op.f('ix_investigation_findings_finding_status'), ['finding_status'], unique=False)

    with op.batch_alter_table('investigation_notes', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_internal', sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column('revision_number', sa.Integer(), nullable=False, server_default='1'))
        batch_op.add_column(sa.Column('parent_note_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_investigation_notes_parent_note_id', 'investigation_notes', ['parent_note_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('investigations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('due_date', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('completion_summary', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('closed_by_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_investigations_due_date'), ['due_date'], unique=False)
        batch_op.create_foreign_key('fk_investigations_closed_by_id', 'users', ['closed_by_id'], ['id'], ondelete='SET NULL')


def downgrade():
    with op.batch_alter_table('investigations', schema=None) as batch_op:
        batch_op.drop_constraint('fk_investigations_closed_by_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_investigations_due_date'))
        batch_op.drop_column('closed_by_id')
        batch_op.drop_column('completion_summary')
        batch_op.drop_column('due_date')

    with op.batch_alter_table('investigation_notes', schema=None) as batch_op:
        batch_op.drop_constraint('fk_investigation_notes_parent_note_id', type_='foreignkey')
        batch_op.drop_column('parent_note_id')
        batch_op.drop_column('revision_number')
        batch_op.drop_column('is_internal')

    with op.batch_alter_table('investigation_findings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_investigation_findings_finding_status'))
        batch_op.drop_column('review_reason')
        batch_op.drop_column('related_signal_ids_json')
        batch_op.drop_column('supporting_evidence_ids_json')
        batch_op.drop_column('finding_status')
        batch_op.drop_column('severity')
        batch_op.drop_column('title')

    with op.batch_alter_table('investigation_assignments', schema=None) as batch_op:
        batch_op.drop_column('reason')

    with op.batch_alter_table('investigation_activities', schema=None) as batch_op:
        batch_op.drop_column('is_system_generated')

    with op.batch_alter_table('evidence_records', schema=None) as batch_op:
        batch_op.drop_constraint('fk_evidence_records_parent_evidence_id', type_='foreignkey')
        batch_op.drop_constraint('fk_evidence_records_reviewed_by_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_evidence_records_sha256_hash'))
        batch_op.drop_index(batch_op.f('ix_evidence_records_evidence_status'))
        batch_op.drop_column('review_note')
        batch_op.drop_column('reviewed_at')
        batch_op.drop_column('reviewed_by_id')
        batch_op.drop_column('parent_evidence_id')
        batch_op.drop_column('version')
        batch_op.drop_column('file_size_bytes')
        batch_op.drop_column('mime_type')
        batch_op.drop_column('file_path')
        batch_op.drop_column('sha256_hash')
        batch_op.drop_column('evidence_status')
