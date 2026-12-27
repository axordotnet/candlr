"""Advance reminders (fork).

Revision ID: fork_001
Revises: 013

This fork keeps its migrations on their own branch, so that a migration added
upstream after 013 never collides with one of ours. Startup therefore runs
`alembic upgrade heads` (plural).
"""
from alembic import op
import sqlalchemy as sa

revision = "fork_001"
down_revision = "013"
branch_labels = ("fork",)
depends_on = None


def upgrade():
    op.add_column("events", sa.Column("advance_days", sa.Integer, nullable=True))
    with op.batch_alter_table("reminder_deliveries") as batch:
        batch.add_column(sa.Column("kind", sa.String(10), nullable=False, server_default="day"))
        batch.drop_constraint("uq_reminder_occurrence_channel", type_="unique")
        batch.create_unique_constraint(
            "uq_reminder_occurrence_channel", ["event_id", "occurrence_date", "channel", "kind"]
        )


def downgrade():
    op.execute("DELETE FROM reminder_deliveries WHERE kind != 'day'")
    with op.batch_alter_table("reminder_deliveries") as batch:
        batch.drop_constraint("uq_reminder_occurrence_channel", type_="unique")
        batch.drop_column("kind")
        batch.create_unique_constraint(
            "uq_reminder_occurrence_channel", ["event_id", "occurrence_date", "channel"]
        )
    with op.batch_alter_table("events") as batch:
        batch.drop_column("advance_days")
