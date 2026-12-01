"""Add bookmarks, study plans, interactive guide progress, and matching/sequencing fields."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "e1f2a3b4c5d7"
down_revision = "d0e1f2a3b4c5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "questions",
        sa.Column("question_type", sa.String(24), nullable=False, server_default="standard"),
    )
    op.add_column(
        "questions",
        sa.Column("interactive_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_check_constraint(
        "question_type_valid",
        "questions",
        "question_type IN ('standard','matching','sequencing')",
    )

    op.add_column(
        "attempt_items",
        sa.Column("question_type", sa.String(24), nullable=False, server_default="standard"),
    )
    op.add_column(
        "attempt_items",
        sa.Column("interactive_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "attempt_items",
        sa.Column("chosen_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_check_constraint(
        "attempt_item_question_type_valid",
        "attempt_items",
        "question_type IN ('standard','matching','sequencing')",
    )

    op.create_table(
        "bookmarks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "question_id", name="uq_bookmarks_user_question"),
    )
    op.create_index("ix_bookmarks_user_id", "bookmarks", ["user_id"])
    op.create_index("ix_bookmarks_question_id", "bookmarks", ["question_id"])
    op.create_index("ix_bookmarks_user_created", "bookmarks", ["user_id", "created_at"])

    op.create_table(
        "study_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lesson_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("lessons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("daily_goal", sa.Integer(), nullable=False, server_default="10"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "lesson_id", name="uq_study_plans_user_lesson"),
        sa.CheckConstraint("daily_goal BETWEEN 1 AND 100", name="daily_goal_valid"),
    )
    op.create_index("ix_study_plans_user_id", "study_plans", ["user_id"])
    op.create_index("ix_study_plans_lesson_id", "study_plans", ["lesson_id"])

    op.create_table(
        "guide_progress",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "pack_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("study_packs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "completed_terms",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "pack_id", name="uq_guide_progress_user_pack"),
    )
    op.create_index("ix_guide_progress_user_id", "guide_progress", ["user_id"])
    op.create_index("ix_guide_progress_pack_id", "guide_progress", ["pack_id"])


def downgrade() -> None:
    op.drop_table("guide_progress")
    op.drop_table("study_plans")
    op.drop_table("bookmarks")
    op.drop_constraint("attempt_item_question_type_valid", "attempt_items", type_="check")
    op.drop_column("attempt_items", "chosen_json")
    op.drop_column("attempt_items", "interactive_data")
    op.drop_column("attempt_items", "question_type")
    op.drop_constraint("question_type_valid", "questions", type_="check")
    op.drop_column("questions", "interactive_data")
    op.drop_column("questions", "question_type")
