"""Add ownership and content integrity columns to JobPosting embeddings."""  # noqa: N999

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b1c2d3e4f5a6"
down_revision: str | Sequence[str] | None = "a9b8c7d6e5f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "job_embeddings",
        sa.Column("business_account_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema="public",
    )
    op.add_column(
        "job_embeddings",
        sa.Column("description_fingerprint", sa.String(length=64), nullable=True),
        schema="public",
    )
    op.create_index(
        "ix_public_job_embeddings_business_account_id",
        "job_embeddings",
        ["business_account_id"],
        schema="public",
    )
    op.create_foreign_key(
        "fk_job_embeddings_business_account_id",
        "job_embeddings",
        "business_accounts",
        ["business_account_id"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_job_embeddings_business_account_id", "job_embeddings", schema="public")
    op.drop_index(
        "ix_public_job_embeddings_business_account_id",
        table_name="job_embeddings",
        schema="public",
    )
    op.drop_column("job_embeddings", "description_fingerprint", schema="public")
    op.drop_column("job_embeddings", "business_account_id", schema="public")
