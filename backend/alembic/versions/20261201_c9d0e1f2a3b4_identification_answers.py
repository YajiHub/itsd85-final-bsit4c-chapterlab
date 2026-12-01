"""Store accepted identification answers and immutable attempt snapshots."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "c9d0e1f2a3b4"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("questions", "attempt_items"):
        op.add_column(
            table,
            sa.Column(
                "accepted_answers", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")
            ),
        )
    op.add_column("attempt_items", sa.Column("chosen_text", sa.Text(), nullable=True))


def downgrade() -> None:
    # Refuse a destructive downgrade while text-based questions or answers exist.
    bind = op.get_bind()
    for table in ("questions", "attempt_items"):
        records = sa.table(table, sa.column("accepted_answers"))
        existing = sa.select(records.c.accepted_answers).where(
            sa.func.jsonb_array_length(records.c.accepted_answers) > 0
        )
        if bind.execute(sa.select(existing.exists())).scalar():
            raise RuntimeError("Cannot downgrade while identification records exist.")
    op.drop_column("attempt_items", "chosen_text")
    for table in ("questions", "attempt_items"):
        op.drop_column(table, "accepted_answers")
