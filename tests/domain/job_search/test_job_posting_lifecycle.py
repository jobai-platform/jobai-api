from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.domain.job_search.entities import JobPosting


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


def test_job_posting_soft_delete_records_timestamp_and_is_deleted_state():
    job = make_job()
    deleted_at = datetime(2026, 12, 7, 16, 30, tzinfo=UTC)

    job.soft_delete(deleted_at)

    assert job.deleted_at == deleted_at
    assert job.is_deleted is True


def test_job_posting_restore_clears_deleted_state():
    job = make_job()
    job.soft_delete(datetime(2026, 12, 7, 16, 30, tzinfo=UTC))

    job.restore()

    assert job.deleted_at is None
    assert job.is_deleted is False


def test_job_posting_rejects_naive_deletion_timestamp():
    with pytest.raises(ValueError, match="timezone-aware"):
        make_job().soft_delete(datetime(2026, 12, 7, 16, 30))
