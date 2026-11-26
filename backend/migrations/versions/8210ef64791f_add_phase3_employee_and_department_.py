"""add_phase3_employee_and_department_fields

Revision ID: 8210ef64791f
Revises: dba91c60f727
Create Date: 2026-11-17 13:15:21.265159

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8210ef64791f'
down_revision: Union[str, Sequence[str], None] = 'dba91c60f727'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    insp = sa.inspect(bind)

    with op.batch_alter_table('departments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('code', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('head_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False))
        batch_op.add_column(sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False))
        batch_op.create_index(batch_op.f('ix_departments_code'), ['code'], unique=True)
        batch_op.create_foreign_key('fk_departments_head_id_employees', 'employees', ['head_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('employees', schema=None) as batch_op:
        batch_op.add_column(sa.Column('first_name', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('last_name', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('work_email', sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column('employment_type', sa.String(length=50), server_default='FULL_TIME', nullable=False))
        batch_op.create_index(batch_op.f('ix_employees_work_email'), ['work_email'], unique=False)

    # Clean up redundant primary key indexes if present in target database
    for tbl in ['departments', 'employees', 'permissions', 'roles', 'users']:
        tbl_indexes = [idx["name"] for idx in insp.get_indexes(tbl)]
        pk_idx = f"ix_{tbl}_id"
        if pk_idx in tbl_indexes:
            with op.batch_alter_table(tbl, schema=None) as batch_op:
                batch_op.drop_index(pk_idx)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('employees', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_employees_work_email'))
        batch_op.drop_column('employment_type')
        batch_op.drop_column('work_email')
        batch_op.drop_column('last_name')
        batch_op.drop_column('first_name')

    with op.batch_alter_table('departments', schema=None) as batch_op:
        batch_op.drop_constraint('fk_departments_head_id_employees', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_departments_code'))
        batch_op.drop_column('updated_at')
        batch_op.drop_column('created_at')
        batch_op.drop_column('head_id')
        batch_op.drop_column('code')
