"""adaptive study sections, question kinds and lesson study style

Revision ID: d9e3f4a5b627
Revises: c8d2e3f4a516
Create Date: 2026-11-30 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "d9e3f4a5b627"
down_revision: str | Sequence[str] | None = "c8d2e3f4a516"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KIND = "kind IS NULL OR kind IN ('recall','distinction','scenario','calculation')"
STYLE = "study_style IN ('auto','theory','applied','problem_solving','case_based')"


def upgrade() -> None:
    op.add_column(
        "lessons",
        sa.Column("study_style", sa.String(length=24), server_default="auto", nullable=False),
    )
    op.create_check_constraint("study_style_valid", "lessons", STYLE)
    op.add_column(
        "study_packs",
        sa.Column("sections", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    for table in ("questions", "attempt_items"):
        op.add_column(table, sa.Column("kind", sa.String(length=16), nullable=True))
        op.create_check_constraint("kind_valid", table, KIND)


def downgrade() -> None:
    for table in ("attempt_items", "questions"):
        op.drop_constraint("kind_valid", table, type_="check")
        op.drop_column(table, "kind")
    op.drop_column("study_packs", "sections")
    op.drop_constraint("study_style_valid", "lessons", type_="check")
    op.drop_column("lessons", "study_style")
