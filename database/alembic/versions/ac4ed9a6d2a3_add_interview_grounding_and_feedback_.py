"""add interview grounding and feedback columns

Revision ID: ac4ed9a6d2a3
Revises: b94d0615112c
Create Date: 2026-12-13 18:23:57.297025

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'ac4ed9a6d2a3'
down_revision: str | Sequence[str] | None = 'b94d0615112c'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "interview_answers",
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
    )
    op.add_column("interview_questions", sa.Column("source_quote", sa.Text(), nullable=True))
    op.add_column("interview_questions", sa.Column("source_page", sa.Integer(), nullable=True))
    op.add_column(
        "interview_questions",
        sa.Column("model_name", sa.String(length=120), nullable=True),
    )
    op.create_check_constraint(
        "ck_interview_questions_source_page_positive",
        "interview_questions",
        "source_page IS NULL OR source_page >= 1",
    )

    op.add_column(
        "interview_sessions",
        sa.Column("job_title", sa.String(length=200), nullable=True),
    )
    op.add_column("interview_sessions", sa.Column("job_description", sa.Text(), nullable=True))
    op.add_column(
        "interview_sessions",
        sa.Column("model_name", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("strength_turn_number", sa.Integer(), nullable=True),
    )
    op.add_column("interview_sessions", sa.Column("strength_text", sa.Text(), nullable=True))
    op.add_column(
        "interview_sessions",
        sa.Column("suggestion_turn_number", sa.Integer(), nullable=True),
    )
    op.add_column("interview_sessions", sa.Column("suggestion_text", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_interview_sessions_strength_turn_valid",
        "interview_sessions",
        "strength_turn_number IS NULL OR (strength_turn_number BETWEEN 1 AND 3)",
    )
    op.create_check_constraint(
        "ck_interview_sessions_suggestion_turn_valid",
        "interview_sessions",
        "suggestion_turn_number IS NULL OR (suggestion_turn_number BETWEEN 1 AND 3)",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "ck_interview_sessions_suggestion_turn_valid",
        "interview_sessions",
        type_="check",
    )
    op.drop_constraint(
        "ck_interview_sessions_strength_turn_valid",
        "interview_sessions",
        type_="check",
    )
    op.drop_column("interview_sessions", "suggestion_text")
    op.drop_column("interview_sessions", "suggestion_turn_number")
    op.drop_column("interview_sessions", "strength_text")
    op.drop_column("interview_sessions", "strength_turn_number")
    op.drop_column("interview_sessions", "model_name")
    op.drop_column("interview_sessions", "job_description")
    op.drop_column("interview_sessions", "job_title")

    op.drop_constraint(
        "ck_interview_questions_source_page_positive",
        "interview_questions",
        type_="check",
    )
    op.drop_column("interview_questions", "model_name")
    op.drop_column("interview_questions", "source_page")
    op.drop_column("interview_questions", "source_quote")
    op.drop_column("interview_answers", "idempotency_key")
