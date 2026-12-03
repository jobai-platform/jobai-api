from uuid import uuid4

import pytest

from app.domain.common.exceptions import ConflictError
from app.domain.job_search.application import Application
from app.domain.job_search.entities import JobPosting
from app.infrastructure.persistence.models.user import UserModel
from app.infrastructure.persistence.repositories.application_sqlalchemy import (
    ApplicationSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.job_posting_sqlalchemy import (
    JobPostingSQLAlchemyRepository,
)


@pytest.mark.asyncio
async def test_application_repository_roundtrips_application(db_session):
    candidate = UserModel(
        email=f"candidate-{uuid4().hex}@example.com",
        hashed_password="hashed",
        role="user",
        is_active=True,
    )
    db_session.add(candidate)
    await db_session.flush()

    job = await JobPostingSQLAlchemyRepository(db_session).upsert(
        JobPosting(
            external_id=f"job-{uuid4().hex}",
            source="linkedin",
            title="Backend Engineer",
            company="Acme",
            location="Geneva",
            description="Build APIs.",
            url="https://example.com/job",
            id=uuid4(),
        )
    )
    application = Application.submit(candidate_id=candidate.id, job_posting_id=job.id)

    repository = ApplicationSQLAlchemyRepository(db_session)
    saved = await repository.create(application)
    found = await repository.get_by_id(saved.id)
    listed = await repository.list_by_candidate(candidate.id)

    assert found is not None
    assert found.candidate_id == candidate.id
    assert found.job_posting_id == job.id
    assert [item.id for item in listed] == [saved.id]


@pytest.mark.asyncio
async def test_application_repository_maps_unique_constraint_to_conflict(db_session):
    candidate = UserModel(
        email=f"candidate-{uuid4().hex}@example.com",
        hashed_password="hashed",
        role="user",
        is_active=True,
    )
    db_session.add(candidate)
    await db_session.flush()

    job = await JobPostingSQLAlchemyRepository(db_session).upsert(
        JobPosting(
            external_id=f"job-{uuid4().hex}",
            source="linkedin",
            title="Backend Engineer",
            company="Acme",
            location="Geneva",
            description="Build APIs.",
            url="https://example.com/job",
            id=uuid4(),
        )
    )
    repository = ApplicationSQLAlchemyRepository(db_session)
    application = Application.submit(candidate_id=candidate.id, job_posting_id=job.id)
    await repository.create(application)

    duplicate = Application.submit(candidate_id=candidate.id, job_posting_id=job.id)
    with pytest.raises(ConflictError, match="application_already_exists"):
        await repository.create(duplicate)
