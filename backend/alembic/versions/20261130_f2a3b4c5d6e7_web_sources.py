"""imported open access sources and the pack material link

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-11-30 22:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "f2a3b4c5d6e7"
down_revision: str | Sequence[str] | None = "e1f2a3b4c5d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SOURCE_COLUMNS = (
    ("source_provider", sa.String(length=16)),
    ("source_id", sa.String(length=64)),
    ("source_url", sa.String(length=500)),
    ("source_authors", sa.String(length=300)),
    ("source_year", sa.Integer()),
    ("source_type", sa.String(length=32)),
    ("licence", sa.String(length=32)),
    ("retrieved_at", sa.DateTime(timezone=True)),
)


def upgrade() -> None:
    for name, type_ in SOURCE_COLUMNS:
        op.add_column("lesson_materials", sa.Column(name, type_, nullable=True))
    op.drop_constraint("kind_valid", "lesson_materials", type_="check")
    op.create_check_constraint(
        "kind_valid", "lesson_materials", "kind IN ('pdf','docx','text','web')"
    )
    op.create_index(
        "uq_lesson_materials_source",
        "lesson_materials",
        ["lesson_id", "source_provider", "source_id"],
        unique=True,
        postgresql_where=sa.text("source_id IS NOT NULL"),
    )
    op.add_column(
        "study_packs",
        sa.Column("material_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "study_packs_material_id_fkey",
        "study_packs",
        "lesson_materials",
        ["material_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_study_packs_material_id", "study_packs", ["material_id"])


def downgrade() -> None:
    op.drop_index("ix_study_packs_material_id", table_name="study_packs")
    op.drop_constraint("study_packs_material_id_fkey", "study_packs", type_="foreignkey")
    op.drop_column("study_packs", "material_id")
    op.drop_index("uq_lesson_materials_source", table_name="lesson_materials")
    op.execute("DELETE FROM lesson_materials WHERE kind = 'web'")
    op.drop_constraint("kind_valid", "lesson_materials", type_="check")
    op.create_check_constraint("kind_valid", "lesson_materials", "kind IN ('pdf','docx','text')")
    for name, _ in reversed(SOURCE_COLUMNS):
        op.drop_column("lesson_materials", name)
