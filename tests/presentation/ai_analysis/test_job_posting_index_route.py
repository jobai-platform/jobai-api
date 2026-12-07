from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.core.dependency import (
    get_get_job_posting_use_case,
    get_restore_job_posting_use_case,
    get_soft_delete_job_posting_use_case,
)
from app.domain.job_search.entities import JobPosting
from app.main import app


@pytest.mark.asyncio
async def test_post_job_posting_index_stores_embedding(
    ai_client,
    auth_headers_for,
    fake_vector_store,
    fake_job_posting_repo,
):
    user_id = uuid4()
    job_posting_id = uuid4()
    fake_job_posting_repo.add(
        JobPosting(
            id=job_posting_id,
            external_id="job-1",
            source="linkedin",
            title="Senior Python Engineer",
            company="Acme",
            location="Geneva",
            description="Senior Python engineer with FastAPI experience.",
            url="https://example.com/jobs/1",
        )
    )

    response = await ai_client.post(
        f"/api/v1/job-postings/{job_posting_id}/index",
        headers=auth_headers_for(user_id, role="admin"),
        json={"description": "Senior Python engineer with FastAPI experience."},
    )

    assert response.status_code == 202
    assert response.json() == {"message": "indexing started"}
    assert await fake_vector_store.get_job(job_posting_id) is not None


@pytest.mark.asyncio
async def test_post_job_posting_index_rejects_empty_description(ai_client, auth_headers_for):
    response = await ai_client.post(
        f"/api/v1/job-postings/{uuid4()}/index",
        headers=auth_headers_for(uuid4(), role="admin"),
        json={"description": ""},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


@pytest.mark.asyncio
async def test_post_job_posting_index_returns_not_found_for_unknown_job(ai_client, auth_headers_for):
    response = await ai_client.post(
        f"/api/v1/job-postings/{uuid4()}/index",
        headers=auth_headers_for(uuid4(), role="user"),
        json={"description": "Build APIs with Python."},
    )

    assert response.status_code == 404
    assert response.json()["code"] == "job_posting_not_found"


@pytest.mark.asyncio
async def test_post_job_posting_index_returns_403_for_unauthorized_owner(
    ai_client, auth_headers_for, fake_job_posting_repo, fake_job_posting_index_authorizer
):
    job_posting_id = uuid4()
    fake_job_posting_repo.add(
        JobPosting(
            id=job_posting_id,
            external_id="job-unauthorized",
            source="linkedin",
            title="Backend Engineer",
            company="Acme",
            location="Geneva",
            description="Build APIs with Python.",
            url="https://example.com/jobs/unauthorized",
        )
    )
    actor_id = uuid4()
    fake_job_posting_index_authorizer.authorized_actor_id = uuid4()

    response = await ai_client.post(
        f"/api/v1/job-postings/{job_posting_id}/index",
        headers=auth_headers_for(actor_id, role="admin"),
        json={"description": "Build APIs with Python."},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "job_posting_index_forbidden"


@pytest.mark.asyncio
async def test_delete_and_restore_job_posting_expose_lifecycle_contract(ai_client, auth_headers_for):
    class FakeLifecycleUseCase:
        def __init__(self):
            self.calls = []

        async def execute(self, job_posting_id, *, actor_id):
            self.calls.append((job_posting_id, actor_id))

    delete_use_case = FakeLifecycleUseCase()
    restore_use_case = FakeLifecycleUseCase()
    app.dependency_overrides[get_soft_delete_job_posting_use_case] = lambda: delete_use_case
    app.dependency_overrides[get_restore_job_posting_use_case] = lambda: restore_use_case
    actor_id = uuid4()
    job_posting_id = uuid4()

    delete_response = await ai_client.delete(
        f"/api/v1/jobs/postings/{job_posting_id}",
        headers=auth_headers_for(actor_id),
    )
    restore_response = await ai_client.post(
        f"/api/v1/jobs/postings/{job_posting_id}/restore",
        headers=auth_headers_for(actor_id),
    )

    assert delete_response.status_code == 204
    assert restore_response.status_code == 204
    assert delete_use_case.calls == [(job_posting_id, actor_id)]
    assert restore_use_case.calls == [(job_posting_id, actor_id)]


@pytest.mark.asyncio
async def test_get_job_posting_exposes_deleted_state_to_authorized_user(ai_client, auth_headers_for):
    class FakeReadUseCase:
        async def execute(self, job_posting_id, *, actor_id):
            job = JobPosting(
                id=job_posting_id,
                external_id="job-1",
                source="linkedin",
                title="Backend Engineer",
                company="Acme",
                location="Geneva",
                description="Build APIs with Python.",
                url="https://example.com/jobs/1",
                deleted_at=datetime(2026, 12, 7, tzinfo=UTC),
            )
            return job

    read_use_case = FakeReadUseCase()
    app.dependency_overrides[get_get_job_posting_use_case] = lambda: read_use_case
    actor_id = uuid4()
    job_posting_id = uuid4()

    response = await ai_client.get(
        f"/api/v1/jobs/postings/{job_posting_id}",
        headers=auth_headers_for(actor_id),
    )

    assert response.status_code == 200
    assert response.json()["is_deleted"] is True
    assert response.json()["deleted_at"] == "2026-12-07T00:00:00Z"
