"""Add fill-in-the-blank and rubric-graded open question types plus rubric feedback columns."""

import sqlalchemy as sa

from alembic import op

revision = "a3b4c5d6e7f9"
down_revision = "f2a3b4c5d6e8"
branch_labels = None
depends_on = None

_NEW_QUESTION_TYPES = (
    "question_type IN ("
    "'standard','multiple_choice','true_false','identification',"
    "'matching','sequencing','enumeration','fill_in_the_blank',"
    "'short_explanation','worked_problem','case_analysis'"
    ")"
)
_OLD_QUESTION_TYPES = "question_type IN ('standard','matching','sequencing','enumeration')"


def upgrade() -> None:
    op.drop_constraint("question_type_valid", "questions", type_="check")
    op.create_check_constraint("question_type_valid", "questions", _NEW_QUESTION_TYPES)

    op.add_column("attempt_items", sa.Column("rubric_feedback", sa.Text(), nullable=True))
    op.add_column("attempt_items", sa.Column("ai_grading_uncertain", sa.Boolean(), nullable=True))
    op.drop_constraint("attempt_item_question_type_valid", "attempt_items", type_="check")
    op.create_check_constraint(
        "attempt_item_question_type_valid", "attempt_items", _NEW_QUESTION_TYPES
    )


def downgrade() -> None:
    op.drop_constraint("attempt_item_question_type_valid", "attempt_items", type_="check")
    op.create_check_constraint(
        "attempt_item_question_type_valid", "attempt_items", _OLD_QUESTION_TYPES
    )
    op.drop_column("attempt_items", "ai_grading_uncertain")
    op.drop_column("attempt_items", "rubric_feedback")

    op.drop_constraint("question_type_valid", "questions", type_="check")
    op.create_check_constraint("question_type_valid", "questions", _OLD_QUESTION_TYPES)
