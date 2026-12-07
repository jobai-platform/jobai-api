from uuid import uuid4

import pytest

from app.domain.job_search.entities import JobPosting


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
