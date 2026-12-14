"""Explicit district and guarded catalogue name correction; preserve partner edits."""
from alembic import op
import sqlalchemy as sa
from uuid import uuid5, NAMESPACE_URL

revision='0009'
down_revision='0008'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('program_info',sa.Column('district',sa.String(80),nullable=False,server_default=''))
    id=str(uuid5(NAMESPACE_URL,'liga/catalog/2026/program/art'))
    op.get_bind().execute(sa.text('UPDATE clubs SET name=:name WHERE id=:id AND name=:old'),
        {'id':id,'old':'Занятия для детей 3–6 лет','name':'Школа творческого развития «Пчёлка»'})

def downgrade():
    op.drop_column('program_info','district')
