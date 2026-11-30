"""lesson materials and study parts

Revision ID: b7c1d2e3f405
Revises: a4034de0691b
Create Date: 2026-11-28 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "b7c1d2e3f405"
down_revision: str | Sequence[str] | None = "a4034de0691b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lesson_materials",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("lesson_id", sa.UUID(), nullable=False),
        sa.Column("owner_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("sections", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('pdf','docx','text')", name="kind_valid"),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_lesson_materials_lesson_id"), "lesson_materials", ["lesson_id"], unique=False
    )
    op.create_index(
        op.f("ix_lesson_materials_owner_id"), "lesson_materials", ["owner_id"], unique=False
    )
    op.create_index(
        "ix_lesson_materials_lesson_position",
        "lesson_materials",
        ["lesson_id", "position"],
        unique=False,
    )
    op.add_column("study_packs", sa.Column("source_label", sa.String(length=300), nullable=True))
    op.add_column(
        "generation_runs", sa.Column("source_label", sa.String(length=300), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("generation_runs", "source_label")
    op.drop_column("study_packs", "source_label")
    op.drop_index("ix_lesson_materials_lesson_position", table_name="lesson_materials")
    op.drop_index(op.f("ix_lesson_materials_owner_id"), table_name="lesson_materials")
    op.drop_index(op.f("ix_lesson_materials_lesson_id"), table_name="lesson_materials")
    op.drop_table("lesson_materials")
