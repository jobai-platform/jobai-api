from uuid import uuid4

import pytest

from app.domain.job_search.entities import JobPosting
from app.infrastructure.persistence.repositories.job_posting_sqlalchemy import (
    JobPostingSQLAlchemyRepository,
)


async def _create_job(db_session):
    return await JobPostingSQLAlchemyRepository(db_session).upsert(
        JobPosting(
            id=uuid4(),
            external_id=f"job-{uuid4().hex}",
            source="linkedin",
            title="Backend Engineer",
            company="Acme",
            location="Geneva",
            description="Build APIs with Python.",
            url="https://example.com/jobs/1",
        )
    )


@pytest.mark.asyncio
async def test_post_application_returns_201(client, db_session, create_user_in_db, jwt_service):
    candidate = await create_user_in_db(email="application-candidate@example.com", password="secret")
    job = await _create_job(db_session)
    token = jwt_service.create_access_token(subject=str(candidate.id), extra={"role": "user"})

    response = await client.post(
        "/api/v1/applications/",
        headers={"Authorization": f"Bearer {token}"},
        json={"job_posting_id": str(job.id), "cover_letter": "I am a strong fit."},
    )

    assert response.status_code == 201
    assert response.json()["candidate_id"] == str(candidate.id)
    assert response.json()["job_posting_id"] == str(job.id)


@pytest.mark.asyncio
async def test_post_application_returns_404_for_unknown_job(client, create_user_in_db, jwt_service):
    candidate = await create_user_in_db(email="missing-job@example.com", password="secret")
    token = jwt_service.create_access_token(subject=str(candidate.id), extra={"role": "user"})

    response = await client.post(
        "/api/v1/applications/",
        headers={"Authorization": f"Bearer {token}"},
        json={"job_posting_id": str(uuid4())},
    )

    assert response.status_code == 404
    assert response.json()["code"] == "job_posting_not_found"


@pytest.mark.asyncio
async def test_list_applications_returns_403_for_another_candidate(
    client,
    create_user_in_db,
    jwt_service,
):
    owner = await create_user_in_db(email="owner@example.com", password="secret")
    other = await create_user_in_db(email="other@example.com", password="secret")
    token = jwt_service.create_access_token(subject=str(owner.id), extra={"role": "user"})

    response = await client.get(
        f"/api/v1/applications/candidate/{other.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "candidate_access_forbidden"


@pytest.mark.asyncio
async def test_application_isolation_between_candidates(
    client,
    db_session,
    create_user_in_db,
    jwt_service,
):
    candidate_a = await create_user_in_db(email="application-owner@example.com", password="secret")
    candidate_b = await create_user_in_db(email="application-attacker@example.com", password="secret")
    job = await _create_job(db_session)
    token_a = jwt_service.create_access_token(subject=str(candidate_a.id), extra={"role": "user"})
    token_b = jwt_service.create_access_token(subject=str(candidate_b.id), extra={"role": "user"})

    created = await client.post(
        "/api/v1/applications/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"job_posting_id": str(job.id), "cover_letter": "Candidate A application."},
    )
    assert created.status_code == 201
    application_id = created.json()["id"]

    own_read = await client.get(
        f"/api/v1/applications/{application_id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert own_read.status_code == 200
    assert own_read.json()["candidate_id"] == str(candidate_a.id)

    cross_read = await client.get(
        f"/api/v1/applications/{application_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert cross_read.status_code == 403
    assert cross_read.json()["code"] == "candidate_access_forbidden"

    cross_list = await client.get(
        f"/api/v1/applications/candidate/{candidate_a.id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert cross_list.status_code == 403
    assert cross_list.json()["code"] == "candidate_access_forbidden"
