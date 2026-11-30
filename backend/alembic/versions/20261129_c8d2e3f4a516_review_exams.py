"""spaced review cards, exam and review attempts

Revision ID: c8d2e3f4a516
Revises: b7c1d2e3f405
Create Date: 2026-11-29 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c8d2e3f4a516"
down_revision: str | Sequence[str] | None = "b7c1d2e3f405"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("attempts", "pack_id", existing_type=sa.UUID(), nullable=True)
    op.add_column(
        "attempts",
        sa.Column("mode", sa.String(length=16), server_default="practice", nullable=False),
    )
    op.execute("UPDATE attempts SET mode = 'retry' WHERE retry_of_attempt_id IS NOT NULL")
    op.create_check_constraint(
        "mode_valid", "attempts", "mode IN ('practice','retry','review','exam')"
    )
    op.add_column("attempts", sa.Column("title", sa.String(length=200), nullable=True))
    op.add_column("attempts", sa.Column("time_limit_seconds", sa.Integer(), nullable=True))
    op.add_column("attempts", sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("attempt_items", sa.Column("source_pack_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "attempt_items_source_pack_id_fkey",
        "attempt_items",
        "study_packs",
        ["source_pack_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        op.f("ix_attempt_items_source_pack_id"), "attempt_items", ["source_pack_id"], unique=False
    )
    op.execute(
        "UPDATE attempt_items i SET source_pack_id = a.pack_id "
        "FROM attempts a WHERE a.id = i.attempt_id"
    )

    op.create_table(
        "review_cards",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("question_id", sa.UUID(), nullable=False),
        sa.Column("pack_id", sa.UUID(), nullable=False),
        sa.Column("box", sa.Integer(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lapses", sa.Integer(), nullable=False),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("box BETWEEN 1 AND 6", name="box_valid"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pack_id"], ["study_packs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "question_id", name="uq_review_cards_user_question"),
    )
    op.create_index(op.f("ix_review_cards_user_id"), "review_cards", ["user_id"], unique=False)
    op.create_index(
        op.f("ix_review_cards_question_id"), "review_cards", ["question_id"], unique=False
    )
    op.create_index(op.f("ix_review_cards_pack_id"), "review_cards", ["pack_id"], unique=False)
    op.create_index("ix_review_cards_user_due", "review_cards", ["user_id", "due_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_review_cards_user_due", table_name="review_cards")
    op.drop_index(op.f("ix_review_cards_pack_id"), table_name="review_cards")
    op.drop_index(op.f("ix_review_cards_question_id"), table_name="review_cards")
    op.drop_index(op.f("ix_review_cards_user_id"), table_name="review_cards")
    op.drop_table("review_cards")
    op.drop_index(op.f("ix_attempt_items_source_pack_id"), table_name="attempt_items")
    op.drop_constraint("attempt_items_source_pack_id_fkey", "attempt_items", type_="foreignkey")
    op.drop_column("attempt_items", "source_pack_id")
    op.drop_column("attempts", "deadline_at")
    op.drop_column("attempts", "time_limit_seconds")
    op.drop_column("attempts", "title")
    op.drop_constraint("mode_valid", "attempts", type_="check")
    op.drop_column("attempts", "mode")
    op.execute("DELETE FROM attempts WHERE pack_id IS NULL")
    op.alter_column("attempts", "pack_id", existing_type=sa.UUID(), nullable=False)
