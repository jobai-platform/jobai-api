"""Create Candidate Applications table.

Revision ID: 7f3c9e2a1b44
Revises: 509e32610a76
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "7f3c9e2a1b44"
down_revision: str | Sequence[str] | None = "c9d2f7a1b4e8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "applications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("cover_letter", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["candidate_id"], ["public.users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_posting_id"], ["public.job_postings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_id", "job_posting_id", name="uq_applications_candidate_job_posting"),
        schema="public",
    )
    op.create_index("ix_public_applications_candidate_id", "applications", ["candidate_id"], schema="public")
    op.create_index("ix_public_applications_job_posting_id", "applications", ["job_posting_id"], schema="public")


def downgrade() -> None:
    op.drop_index("ix_public_applications_job_posting_id", table_name="applications", schema="public")
    op.drop_index("ix_public_applications_candidate_id", table_name="applications", schema="public")
    op.drop_table("applications", schema="public")
