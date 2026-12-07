from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.application.job_search.application_use_cases import (
    CreateApplicationCommand,
    CreateApplicationUseCase,
    GetApplicationUseCase,
    ListCandidateApplicationsUseCase,
)
from app.domain.common.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.domain.job_search.entities import JobPosting
from tests.fakes.job_search.in_memory_application_repo import InMemoryApplicationRepository
from tests.fakes.job_search.in_memory_job_posting_repo import InMemoryJobPostingRepository


def make_job() -> JobPosting:
    return JobPosting(
        id=uuid4(),
        external_id="external-1",
        source="linkedin",
        title="Backend Engineer",
        company="Acme",
        location="Geneva",
        description="Build APIs with Python.",
        url="https://example.com/jobs/1",
    )


@pytest.mark.asyncio
async def test_candidate_can_create_application_for_existing_job():
    job = make_job()
    candidate_id = uuid4()
    applications = InMemoryApplicationRepository()
    use_case = CreateApplicationUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        application_repo=applications,
    )

    result = await use_case.execute(
        CreateApplicationCommand(
            candidate_id=candidate_id,
            job_posting_id=job.id,
            cover_letter="Please consider my application.",
        ),
        current_user_id=candidate_id,
    )

    assert result.candidate_id == candidate_id
    assert await applications.get_by_id(result.id) == result


@pytest.mark.asyncio
async def test_cross_candidate_application_creation_is_forbidden():
    job = make_job()
    use_case = CreateApplicationUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        application_repo=InMemoryApplicationRepository(),
    )

    with pytest.raises(ForbiddenError):
        await use_case.execute(
            CreateApplicationCommand(candidate_id=uuid4(), job_posting_id=job.id),
            current_user_id=uuid4(),
        )


@pytest.mark.asyncio
async def test_application_creation_requires_existing_job():
    candidate_id = uuid4()
    use_case = CreateApplicationUseCase(
        job_posting_repo=InMemoryJobPostingRepository(),
        application_repo=InMemoryApplicationRepository(),
    )

    with pytest.raises(NotFoundError):
        await use_case.execute(
            CreateApplicationCommand(candidate_id=candidate_id, job_posting_id=uuid4()),
            current_user_id=candidate_id,
        )


@pytest.mark.asyncio
async def test_duplicate_application_is_rejected():
    job = make_job()
    candidate_id = uuid4()
    use_case = CreateApplicationUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        application_repo=InMemoryApplicationRepository(),
    )
    command = CreateApplicationCommand(candidate_id=candidate_id, job_posting_id=job.id)

    await use_case.execute(command, current_user_id=candidate_id)

    with pytest.raises(ConflictError):
        await use_case.execute(command, current_user_id=candidate_id)


@pytest.mark.asyncio
async def test_application_creation_is_rejected_for_deleted_job():
    job = make_job()
    job.soft_delete(datetime.now(UTC))
    candidate_id = uuid4()
    use_case = CreateApplicationUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        application_repo=InMemoryApplicationRepository(),
    )

    with pytest.raises(ConflictError, match="deleted"):
        await use_case.execute(
            CreateApplicationCommand(candidate_id=candidate_id, job_posting_id=job.id),
            current_user_id=candidate_id,
        )


@pytest.mark.asyncio
async def test_get_application_rejects_cross_candidate_access():
    job = make_job()
    candidate_id = uuid4()
    applications = InMemoryApplicationRepository()
    created = await CreateApplicationUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        application_repo=applications,
    ).execute(
        CreateApplicationCommand(candidate_id=candidate_id, job_posting_id=job.id),
        current_user_id=candidate_id,
    )

    with pytest.raises(ForbiddenError):
        await GetApplicationUseCase(applications).execute(created.id, current_user_id=uuid4())


@pytest.mark.asyncio
async def test_candidate_can_read_application_with_deleted_job_marked():
    job = make_job()
    candidate_id = uuid4()
    applications = InMemoryApplicationRepository()
    application = await CreateApplicationUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        application_repo=applications,
    ).execute(
        CreateApplicationCommand(candidate_id=candidate_id, job_posting_id=job.id),
        current_user_id=candidate_id,
    )
    job.soft_delete(datetime.now(UTC))
    job_repo = InMemoryJobPostingRepository([job])

    result = await GetApplicationUseCase(applications, job_repo).execute(
        application.id,
        current_user_id=candidate_id,
    )

    assert result.is_job_posting_deleted is True
    assert result.job_posting_deleted_at == job.deleted_at


@pytest.mark.asyncio
async def test_list_applications_is_scoped_to_current_candidate():
    applications = InMemoryApplicationRepository()
    candidate_id = uuid4()
    result = await ListCandidateApplicationsUseCase(applications).execute(
        candidate_id=candidate_id,
        current_user_id=candidate_id,
    )

    assert result == []
