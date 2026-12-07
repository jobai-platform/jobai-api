"""Add soft-delete state to JobPostings."""  # noqa: N999

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "c3d4e5f6a7b8"
down_revision: str | Sequence[str] | None = "b1c2d3e4f5a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "job_postings",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )
    op.create_index(
        "ix_job_postings_deleted_at",
        "job_postings",
        ["deleted_at"],
        schema="public",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_job_postings_deleted_at",
        table_name="job_postings",
        schema="public",
    )
    op.drop_column("job_postings", "deleted_at", schema="public")
