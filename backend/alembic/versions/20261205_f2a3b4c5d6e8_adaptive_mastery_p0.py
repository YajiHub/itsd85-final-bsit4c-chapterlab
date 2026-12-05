"""Add knowledge blueprint, mastery concept/dimension tags, and enumeration prep columns."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "f2a3b4c5d6e8"
down_revision = "e1f2a3b4c5d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "study_packs",
        sa.Column("blueprint", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "study_packs",
        sa.Column("blueprint_version", sa.Integer(), nullable=False, server_default="1"),
    )

    op.add_column("questions", sa.Column("concept_id", sa.String(120), nullable=True))
    op.add_column("questions", sa.Column("dimension", sa.String(32), nullable=True))
    op.drop_constraint("question_type_valid", "questions", type_="check")
    op.create_check_constraint(
        "question_type_valid",
        "questions",
        "question_type IN ('standard','matching','sequencing','enumeration')",
    )

    op.add_column("attempt_items", sa.Column("concept_id", sa.String(120), nullable=True))
    op.add_column("attempt_items", sa.Column("dimension", sa.String(32), nullable=True))
    op.add_column("attempt_items", sa.Column("score_fraction", sa.Float(), nullable=True))
    op.add_column(
        "attempt_items",
        sa.Column("chosen_items", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.drop_constraint("attempt_item_question_type_valid", "attempt_items", type_="check")
    op.create_check_constraint(
        "attempt_item_question_type_valid",
        "attempt_items",
        "question_type IN ('standard','matching','sequencing','enumeration')",
    )


def downgrade() -> None:
    op.drop_constraint("attempt_item_question_type_valid", "attempt_items", type_="check")
    op.create_check_constraint(
        "attempt_item_question_type_valid",
        "attempt_items",
        "question_type IN ('standard','matching','sequencing')",
    )
    op.drop_column("attempt_items", "chosen_items")
    op.drop_column("attempt_items", "score_fraction")
    op.drop_column("attempt_items", "dimension")
    op.drop_column("attempt_items", "concept_id")

    op.drop_constraint("question_type_valid", "questions", type_="check")
    op.create_check_constraint(
        "question_type_valid",
        "questions",
        "question_type IN ('standard','matching','sequencing')",
    )
    op.drop_column("questions", "dimension")
    op.drop_column("questions", "concept_id")

    op.drop_column("study_packs", "blueprint_version")
    op.drop_column("study_packs", "blueprint")
