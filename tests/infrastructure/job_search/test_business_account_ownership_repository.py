from uuid import uuid4

import pytest

from app.domain.job_search.entities import JobPosting
from app.infrastructure.persistence.models.business_account import BusinessAccountModel
from app.infrastructure.persistence.repositories.business_account_sqlalchemy import (
    BusinessAccountSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.job_posting_sqlalchemy import (
    JobPostingSQLAlchemyRepository,
)


@pytest.mark.asyncio
async def test_job_posting_repository_round_trips_business_account_id(
    db_session,
    create_user_in_db,
):
    owner = await create_user_in_db(email="business-owner@example.com", role="admin")
    account_id = uuid4()
    db_session.add(
        BusinessAccountModel(
            id=account_id,
            name="Acme",
            owner_user_id=owner.id,
        )
    )
    await db_session.flush()

    job = JobPosting(
        id=uuid4(),
        external_id="owned-job-1",
        source="linkedin",
        title="Backend Engineer",
        company="Acme",
        location="Geneva",
        description="Build APIs.",
        url="https://example.com/jobs/owned-job-1",
        business_account_id=account_id,
    )
    persisted = await JobPostingSQLAlchemyRepository(db_session).upsert(job)
    loaded = await JobPostingSQLAlchemyRepository(db_session).get_by_id(persisted.id)

    assert loaded is not None
    assert loaded.business_account_id == account_id
    loaded_account = await BusinessAccountSQLAlchemyRepository(db_session).get_by_id(account_id)
    assert loaded_account is not None
    assert loaded_account.name == "Acme"
    assert loaded_account.owner_user_id == owner.id
