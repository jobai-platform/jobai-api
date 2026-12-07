from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.application.ai_analysis.use_cases import IndexJobPostingCommand, IndexJobPostingUseCase
from app.domain.common.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.domain.job_search.entities import JobPosting
from tests.fakes.ai_analysis.fake_embedding_port import FakeEmbeddingPort
from tests.fakes.ai_analysis.fake_job_posting_index_authorizer import FakeJobPostingIndexAuthorizer
from tests.fakes.ai_analysis.fake_vector_store import FakeVectorStore
from tests.fakes.job_search.in_memory_job_posting_repo import InMemoryJobPostingRepository


def make_job(job_id):
    return JobPosting(
        id=job_id,
        external_id="external-job",
        source="linkedin",
        title="Backend Engineer",
        company="Acme",
        location="Geneva",
        description="Senior Python developer needed. FastAPI, PostgreSQL required.",
        url="https://example.com/jobs/1",
    )


@pytest.mark.asyncio
async def test_index_job_posting_upserts_embedding():
    vector_store = FakeVectorStore()
    job_id = uuid4()
    job_repo = InMemoryJobPostingRepository([make_job(job_id)])

    use_case = IndexJobPostingUseCase(
        job_posting_repo=job_repo,
        authorizer=FakeJobPostingIndexAuthorizer(),
        embedding=FakeEmbeddingPort(),
        vector_store=vector_store,
    )
    await use_case.execute(
        IndexJobPostingCommand(
            job_posting_id=job_id,
            description="Senior Python developer needed. FastAPI, PostgreSQL required.",
        ),
        current_user_id=uuid4(),
    )

    stored = await vector_store.get_job(job_id)
    assert stored is not None
    assert stored.job_posting_id == job_id
    assert len(stored.vector) == 768


@pytest.mark.asyncio
async def test_index_job_posting_raises_on_empty_description():
    use_case = IndexJobPostingUseCase(
        job_posting_repo=InMemoryJobPostingRepository(),
        authorizer=FakeJobPostingIndexAuthorizer(),
        embedding=FakeEmbeddingPort(),
        vector_store=FakeVectorStore(),
    )

    with pytest.raises(BadRequestError, match="description"):
        await use_case.execute(
            IndexJobPostingCommand(job_posting_id=uuid4(), description="   "),
            current_user_id=uuid4(),
        )


@pytest.mark.asyncio
async def test_index_job_posting_checks_existence_before_authorization():
    authorizer = FakeJobPostingIndexAuthorizer()
    use_case = IndexJobPostingUseCase(
        job_posting_repo=InMemoryJobPostingRepository(),
        authorizer=authorizer,
        embedding=FakeEmbeddingPort(),
        vector_store=FakeVectorStore(),
    )

    with pytest.raises(NotFoundError):
        await use_case.execute(
            IndexJobPostingCommand(
                job_posting_id=uuid4(),
                description="Senior Python developer needed. FastAPI, PostgreSQL required.",
            ),
            current_user_id=uuid4(),
        )

    assert authorizer.calls == []


@pytest.mark.asyncio
async def test_index_job_posting_stores_metadata():
    vector_store = FakeVectorStore()
    job_id = uuid4()
    job_repo = InMemoryJobPostingRepository([make_job(job_id)])

    use_case = IndexJobPostingUseCase(
        job_posting_repo=job_repo,
        authorizer=FakeJobPostingIndexAuthorizer(),
        embedding=FakeEmbeddingPort(),
        vector_store=vector_store,
    )
    await use_case.execute(
        IndexJobPostingCommand(
            job_posting_id=job_id,
            description="Senior Python developer needed. FastAPI, PostgreSQL required.",
            metadata={"title": "Backend Engineer", "company": "Acme"},
        ),
        current_user_id=uuid4(),
    )

    stored = await vector_store.get_job(job_id)
    assert stored.metadata["title"] == "Backend Engineer"
    assert stored.metadata["company"] == "Acme"


@pytest.mark.asyncio
async def test_index_job_posting_records_description_fingerprint_and_owner():
    vector_store = FakeVectorStore()
    job_id = uuid4()
    business_account_id = uuid4()
    job = make_job(job_id)
    job.business_account_id = business_account_id
    job_repo = InMemoryJobPostingRepository([job])
    use_case = IndexJobPostingUseCase(
        job_posting_repo=job_repo,
        authorizer=FakeJobPostingIndexAuthorizer(),
        embedding=FakeEmbeddingPort(),
        vector_store=vector_store,
    )

    await use_case.execute(
        IndexJobPostingCommand(job_posting_id=job_id, description=job.description),
        current_user_id=uuid4(),
    )

    stored = await vector_store.get_job(job_id)
    assert stored is not None
    assert stored.metadata["business_account_id"] == str(business_account_id)
    assert len(stored.metadata["description_fingerprint"]) == 64


@pytest.mark.asyncio
async def test_reindexing_unchanged_job_is_idempotent():
    vector_store = FakeVectorStore()
    embedding = FakeEmbeddingPort()
    job_id = uuid4()
    job = make_job(job_id)
    use_case = IndexJobPostingUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        authorizer=FakeJobPostingIndexAuthorizer(),
        embedding=embedding,
        vector_store=vector_store,
    )
    command = IndexJobPostingCommand(job_posting_id=job_id, description=job.description)

    await use_case.execute(command, current_user_id=uuid4())
    await use_case.execute(command, current_user_id=uuid4())

    assert embedding.calls == 1


@pytest.mark.asyncio
async def test_index_job_posting_maps_vector_store_failure_to_service_unavailable():
    class UnavailableVectorStore(FakeVectorStore):
        async def upsert_job(self, job_posting_id, vector, metadata):
            raise TimeoutError("vector store timed out")

    job_id = uuid4()
    job = make_job(job_id)
    use_case = IndexJobPostingUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        authorizer=FakeJobPostingIndexAuthorizer(),
        embedding=FakeEmbeddingPort(),
        vector_store=UnavailableVectorStore(),
    )

    with pytest.raises(ServiceUnavailableError, match="vector_store_unavailable"):
        await use_case.execute(
            IndexJobPostingCommand(job_posting_id=job_id, description=job.description),
            current_user_id=uuid4(),
        )


@pytest.mark.asyncio
async def test_index_job_posting_rejects_unknown_job():
    use_case = IndexJobPostingUseCase(
        job_posting_repo=InMemoryJobPostingRepository(),
        authorizer=FakeJobPostingIndexAuthorizer(),
        embedding=FakeEmbeddingPort(),
        vector_store=FakeVectorStore(),
    )

    with pytest.raises(NotFoundError):
        await use_case.execute(
            IndexJobPostingCommand(
                job_posting_id=uuid4(),
                description="Senior Python developer needed. FastAPI, PostgreSQL required.",
            ),
            current_user_id=uuid4(),
        )


@pytest.mark.asyncio
async def test_index_job_posting_rejects_deleted_job():
    job_id = uuid4()
    job = make_job(job_id)
    job.soft_delete(datetime.now(UTC))
    use_case = IndexJobPostingUseCase(
        job_posting_repo=InMemoryJobPostingRepository([job]),
        authorizer=FakeJobPostingIndexAuthorizer(),
        embedding=FakeEmbeddingPort(),
        vector_store=FakeVectorStore(),
    )

    with pytest.raises(ConflictError, match="deleted"):
        await use_case.execute(
            IndexJobPostingCommand(job_posting_id=job_id, description=job.description),
            current_user_id=uuid4(),
        )
