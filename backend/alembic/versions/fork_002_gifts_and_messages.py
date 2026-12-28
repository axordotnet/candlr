"""Gifts and prepared messages (fork).

Revision ID: fork_002
Revises: fork_001
"""
from alembic import op
import sqlalchemy as sa

revision = "fork_002"
down_revision = "fork_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "gifts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("person_id", sa.Integer, sa.ForeignKey("people.id", ondelete="CASCADE"), nullable=False),
        sa.Column("idea", sa.String(200), nullable=False),
        sa.Column("price_cents", sa.Integer, nullable=True),
        sa.Column("link", sa.String(2000), nullable=True),
        sa.Column("status", sa.String(10), nullable=False, server_default="idea"),
        sa.Column("status_date", sa.Date, nullable=False),
        sa.Column("given_year", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_gifts_person_id", "gifts", ["person_id"])
    op.add_column("events", sa.Column("message", sa.Text, nullable=True))
    op.add_column("events", sa.Column("message_date", sa.Date, nullable=True))


def downgrade():
    with op.batch_alter_table("events") as batch:
        batch.drop_column("message_date")
        batch.drop_column("message")
    op.drop_index("ix_gifts_person_id", table_name="gifts")
    op.drop_table("gifts")
