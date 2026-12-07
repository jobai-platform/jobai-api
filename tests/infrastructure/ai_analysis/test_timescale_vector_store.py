from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import OperationalError
from sqlalchemy.sql import Select

from app.domain.common.exceptions import ConflictError, ServiceUnavailableError
from app.infrastructure.ai.timescale_vector_store import TimescaleVectorStoreAdapter


@pytest.mark.asyncio
async def test_job_embedding_upsert_maps_vector_store_timeout():
    class TimeoutSession:
        async def execute(self, statement):
            raise TimeoutError("database timeout")

    adapter = TimescaleVectorStoreAdapter(session=TimeoutSession())

    with pytest.raises(ServiceUnavailableError, match="vector_store_unavailable"):
        await adapter.upsert_job(uuid4(), [0.1] * 768, {"description_fingerprint": "a" * 64})


@pytest.mark.asyncio
async def test_job_embedding_upsert_rejects_deleted_job_posting():
    class DeletedJobSession:
        async def execute(self, statement):
            return SimpleNamespace(scalar_one_or_none=lambda: datetime.now(UTC))

    adapter = TimescaleVectorStoreAdapter(session=DeletedJobSession())

    with pytest.raises(ConflictError, match="deleted"):
        await adapter.upsert_job(uuid4(), [0.1] * 768, {})


@pytest.mark.asyncio
async def test_job_embedding_upsert_locks_job_posting_before_insert():
    statements = []

    class ActiveJobSession:
        async def execute(self, statement):
            statements.append(statement)
            if len(statements) == 1:
                return SimpleNamespace(scalar_one_or_none=lambda: None)
            return SimpleNamespace()

    adapter = TimescaleVectorStoreAdapter(session=ActiveJobSession())

    await adapter.upsert_job(uuid4(), [0.1] * 768, {})

    assert len(statements) == 2
    assert isinstance(statements[0], Select)
    assert "FOR UPDATE" in str(statements[0].compile(dialect=postgresql.dialect()))


@pytest.mark.asyncio
async def test_job_embedding_invalidation_maps_vector_store_timeout():
    class TimeoutSession:
        async def execute(self, statement):
            raise TimeoutError("database timeout")

    adapter = TimescaleVectorStoreAdapter(session=TimeoutSession())

    with pytest.raises(ServiceUnavailableError, match="vector_store_unavailable"):
        await adapter.invalidate(uuid4())


@pytest.mark.asyncio
async def test_job_embedding_invalidation_maps_sqlalchemy_failure():
    class DatabaseFailureSession:
        async def execute(self, statement):
            raise OperationalError("DELETE", {}, ConnectionError("database unavailable"))

    adapter = TimescaleVectorStoreAdapter(session=DatabaseFailureSession())

    with pytest.raises(ServiceUnavailableError, match="vector_store_unavailable"):
        await adapter.invalidate(uuid4())
