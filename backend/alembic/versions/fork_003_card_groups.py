"""A group on each card (fork).

Revision ID: fork_003
Revises: fork_002
"""
from alembic import op
import sqlalchemy as sa

revision = "fork_003"
down_revision = "fork_002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("people", sa.Column("group_name", sa.String(50), nullable=True))


def downgrade():
    with op.batch_alter_table("people") as batch:
        batch.drop_column("group_name")
