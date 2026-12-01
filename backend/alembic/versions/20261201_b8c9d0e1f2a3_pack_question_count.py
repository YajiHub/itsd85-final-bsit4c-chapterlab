"""Allow larger study packs."""

from alembic import op

revision = "b8c9d0e1f2a3"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("position_valid", "questions", type_="check")
    op.create_check_constraint("position_valid", "questions", "position BETWEEN 1 AND 20")


def downgrade() -> None:
    op.drop_constraint("position_valid", "questions", type_="check")
    op.create_check_constraint("position_valid", "questions", "position BETWEEN 1 AND 5")
