"""Preserve source labels for fresh exam snapshots."""

import sqlalchemy as sa

from alembic import op

revision = "d0e1f2a3b4c5"
down_revision = "c9d0e1f2a3b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("attempt_items", sa.Column("source_label", sa.String(300), nullable=True))


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(
            sa.text("SELECT EXISTS (SELECT 1 FROM attempt_items WHERE source_label IS NOT NULL)")
        )
        .scalar()
    ):
        raise RuntimeError("Cannot downgrade while fresh exam citations exist.")
    op.drop_column("attempt_items", "source_label")
