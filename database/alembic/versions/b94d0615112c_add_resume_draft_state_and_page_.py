"""add resume draft state and page snapshots

Revision ID: b94d0615112c
Revises: 80ac63dd28c8
Create Date: 2026-12-11 15:19:35.192421

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b94d0615112c'
down_revision: str | Sequence[str] | None = '80ac63dd28c8'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "resume_pages",
        sa.Column("draft_text", sa.Text(), server_default="", nullable=False),
    )
    op.execute("UPDATE resume_pages SET draft_text = extracted_text")
    op.alter_column("resume_pages", "draft_text", server_default=None)

    op.add_column(
        "resume_pages",
        sa.Column("is_blank", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.execute("UPDATE resume_pages SET is_blank = (btrim(extracted_text) = '')")
    op.alter_column("resume_pages", "is_blank", server_default=None)

    op.add_column(
        "resume_pages",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column(
        "resume_revisions",
        sa.Column("pages_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "resumes",
        sa.Column("status", sa.String(length=32), server_default="draft", nullable=False),
    )
    op.create_check_constraint(
        "ck_resumes_status_valid",
        "resumes",
        "status IN ('draft', 'confirmed')",
    )
    op.alter_column("resumes", "status", server_default=None)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("ck_resumes_status_valid", "resumes", type_="check")
    op.drop_column("resumes", "status")
    op.drop_column("resume_revisions", "pages_snapshot")
    op.drop_column("resume_pages", "updated_at")
    op.drop_column("resume_pages", "is_blank")
    op.drop_column("resume_pages", "draft_text")
