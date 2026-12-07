from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.application.job_search.job_posting_read_use_cases import GetJobPostingUseCase
from app.domain.common.exceptions import NotFoundError
from app.domain.job_search.entities import JobPosting
from tests.fakes.job_search.in_memory_job_posting_repo import InMemoryJobPostingRepository


class FakeLifecycleAuthorizer:
    def __init__(self, authorized: bool) -> None:
        self.authorized = authorized

    async def authorize(self, actor_id, job_posting):
        if not self.authorized:
            from app.domain.common.exceptions import ForbiddenError

            raise ForbiddenError(code="forbidden")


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
        business_account_id=uuid4(),
    )


@pytest.mark.asyncio
async def test_owner_or_admin_can_read_deleted_job_posting():
    job = make_job()
    job.soft_delete(datetime(2026, 12, 7, tzinfo=UTC))

    result = await GetJobPostingUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        authorizer=FakeLifecycleAuthorizer(authorized=True),
    ).execute(job.id, actor_id=uuid4())

    assert result.deleted_at == datetime(2026, 12, 7, tzinfo=UTC)
    assert result.is_deleted is True


@pytest.mark.asyncio
async def test_unauthorized_read_of_deleted_job_posting_is_hidden():
    job = make_job()
    job.soft_delete(datetime(2026, 12, 7, tzinfo=UTC))

    with pytest.raises(NotFoundError, match="not found"):
        await GetJobPostingUseCase(
            job_posting_repo=InMemoryJobPostingRepository([job]),
            authorizer=FakeLifecycleAuthorizer(authorized=False),
        ).execute(job.id, actor_id=uuid4())
