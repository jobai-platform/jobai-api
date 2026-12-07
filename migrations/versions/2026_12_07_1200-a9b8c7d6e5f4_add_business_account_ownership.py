"""Add BusinessAccount ownership to JobPostings.

Revision ID: a9b8c7d6e5f4
Revises: 7f3c9e2a1b44
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "a9b8c7d6e5f4"
down_revision: str | Sequence[str] | None = "7f3c9e2a1b44"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "business_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.ForeignKeyConstraint(["owner_user_id"], ["public.users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        schema="public",
    )
    op.create_index(
        "ix_public_business_accounts_owner_user_id",
        "business_accounts",
        ["owner_user_id"],
        schema="public",
    )
    op.add_column(
        "job_postings",
        sa.Column("business_account_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema="public",
    )
    op.create_index(
        "ix_public_job_postings_business_account_id",
        "job_postings",
        ["business_account_id"],
        schema="public",
    )
    op.create_foreign_key(
        "fk_job_postings_business_account_id",
        "job_postings",
        "business_accounts",
        ["business_account_id"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_job_postings_business_account_id", "job_postings", schema="public")
    op.drop_index(
        "ix_public_job_postings_business_account_id",
        table_name="job_postings",
        schema="public",
    )
    op.drop_column("job_postings", "business_account_id", schema="public")
    op.drop_index(
        "ix_public_business_accounts_owner_user_id",
        table_name="business_accounts",
        schema="public",
    )
    op.drop_table("business_accounts", schema="public")
