from datetime import UTC, datetime
import logging
from uuid import uuid4

import pytest

from app.application.job_search.job_posting_lifecycle_use_cases import (
    RestoreJobPostingUseCase,
    SoftDeleteJobPostingUseCase,
)
from app.domain.common.exceptions import ConflictError
from app.domain.job_search.entities import JobPosting
from tests.fakes.job_search.in_memory_job_posting_repo import InMemoryJobPostingRepository


class FakeLifecycleAuthorizer:
    async def authorize(self, actor_id, job_posting):
        return None


class FakeEmbeddingInvalidator:
    def __init__(self, events=None):
        self.deleted_ids = []
        self.events = events

    async def invalidate(self, job_posting_id):
        if self.events is not None:
            self.events.append("invalidate")
        self.deleted_ids.append(job_posting_id)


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
async def test_soft_delete_invalidates_embeddings_and_marks_job_deleted():
    job = make_job()
    repo = InMemoryJobPostingRepository([job])
    invalidator = FakeEmbeddingInvalidator()

    await SoftDeleteJobPostingUseCase(
        job_posting_repo=repo,
        authorizer=FakeLifecycleAuthorizer(),
        embedding_invalidator=invalidator,
    ).execute(job.id, actor_id=uuid4(), deleted_at=datetime(2026, 12, 7, tzinfo=UTC))

    assert (await repo.get_by_id(job.id)).is_deleted is True
    assert invalidator.deleted_ids == [job.id]


@pytest.mark.asyncio
async def test_soft_delete_persists_deleted_state_before_invalidating_embeddings():
    events = []
    job = make_job()

    class OrderedRepository(InMemoryJobPostingRepository):
        async def soft_delete(self, job_posting_id, deleted_at):
            events.append("soft_delete")
            return await super().soft_delete(job_posting_id, deleted_at)

    await SoftDeleteJobPostingUseCase(
        job_posting_repo=OrderedRepository([job]),
        authorizer=FakeLifecycleAuthorizer(),
        embedding_invalidator=FakeEmbeddingInvalidator(events),
    ).execute(job.id, actor_id=uuid4(), deleted_at=datetime(2026, 12, 7, tzinfo=UTC))

    assert events == ["soft_delete", "invalidate"]


@pytest.mark.asyncio
async def test_soft_delete_rejects_when_persistence_loses_the_state_transition():
    job = make_job()

    class ConcurrentRepository(InMemoryJobPostingRepository):
        async def soft_delete(self, job_posting_id, deleted_at):
            return False

    invalidator = FakeEmbeddingInvalidator()

    with pytest.raises(ConflictError, match="already deleted"):
        await SoftDeleteJobPostingUseCase(
            job_posting_repo=ConcurrentRepository([job]),
            authorizer=FakeLifecycleAuthorizer(),
            embedding_invalidator=invalidator,
        ).execute(job.id, actor_id=uuid4())

    assert invalidator.deleted_ids == []


@pytest.mark.asyncio
async def test_soft_delete_rejects_already_deleted_job():
    job = make_job()
    job.soft_delete(datetime(2026, 12, 7, tzinfo=UTC))

    with pytest.raises(ConflictError, match="already deleted"):
        await SoftDeleteJobPostingUseCase(
            job_posting_repo=InMemoryJobPostingRepository([job]),
            authorizer=FakeLifecycleAuthorizer(),
            embedding_invalidator=FakeEmbeddingInvalidator(),
        ).execute(job.id, actor_id=uuid4())


@pytest.mark.asyncio
async def test_restore_clears_deleted_state_without_reindexing():
    job = make_job()
    job.soft_delete(datetime(2026, 12, 7, tzinfo=UTC))
    repo = InMemoryJobPostingRepository([job])

    await RestoreJobPostingUseCase(
        job_posting_repo=repo,
        authorizer=FakeLifecycleAuthorizer(),
    ).execute(job.id, actor_id=uuid4())

    assert (await repo.get_by_id(job.id)).is_deleted is False


@pytest.mark.asyncio
async def test_restore_rejects_when_persistence_loses_the_state_transition():
    job = make_job()
    job.soft_delete(datetime(2026, 12, 7, tzinfo=UTC))

    class ConcurrentRepository(InMemoryJobPostingRepository):
        async def restore(self, job_posting_id):
            return False

    with pytest.raises(ConflictError, match="not deleted"):
        await RestoreJobPostingUseCase(
            job_posting_repo=ConcurrentRepository([job]),
            authorizer=FakeLifecycleAuthorizer(),
        ).execute(job.id, actor_id=uuid4())


@pytest.mark.asyncio
async def test_lifecycle_audit_records_success_result(caplog):
    job = make_job()

    with caplog.at_level(logging.INFO):
        await SoftDeleteJobPostingUseCase(
            job_posting_repo=InMemoryJobPostingRepository([job]),
            authorizer=FakeLifecycleAuthorizer(),
            embedding_invalidator=FakeEmbeddingInvalidator(),
        ).execute(job.id, actor_id=uuid4())

    assert "job_posting_lifecycle_audit" in caplog.text
    assert "result=success" in caplog.text


@pytest.mark.asyncio
async def test_restore_audit_records_timestamp(caplog):
    job = make_job()
    job.soft_delete(datetime(2026, 12, 7, tzinfo=UTC))

    with caplog.at_level(logging.INFO):
        await RestoreJobPostingUseCase(
            job_posting_repo=InMemoryJobPostingRepository([job]),
            authorizer=FakeLifecycleAuthorizer(),
        ).execute(job.id, actor_id=uuid4())

    restore_record = next(record.message for record in caplog.records if "action=restore" in record.message)
    assert "restored_at=" in restore_record
    assert "result=success" in restore_record
