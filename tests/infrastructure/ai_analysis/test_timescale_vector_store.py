from uuid import uuid4

import pytest

from app.domain.common.exceptions import ServiceUnavailableError
from app.infrastructure.ai.timescale_vector_store import TimescaleVectorStoreAdapter


@pytest.mark.asyncio
async def test_job_embedding_upsert_maps_vector_store_timeout():
    class TimeoutSession:
        async def execute(self, statement):
            raise TimeoutError("database timeout")

    adapter = TimescaleVectorStoreAdapter(session=TimeoutSession())

    with pytest.raises(ServiceUnavailableError, match="vector_store_unavailable"):
        await adapter.upsert_job(uuid4(), [0.1] * 768, {"description_fingerprint": "a" * 64})
