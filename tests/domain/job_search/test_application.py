from uuid import uuid4

import pytest

from app.domain.job_search.application import Application, ApplicationStatus


def test_submit_application_creates_submitted_application():
    candidate_id = uuid4()
    job_posting_id = uuid4()

    application = Application.submit(
        candidate_id=candidate_id,
        job_posting_id=job_posting_id,
        cover_letter="I am interested in this role.",
    )

    assert application.candidate_id == candidate_id
    assert application.job_posting_id == job_posting_id
    assert application.status == ApplicationStatus.SUBMITTED
    assert application.cover_letter == "I am interested in this role."
    assert application.created_at is not None


def test_submit_application_rejects_blank_cover_letter():
    with pytest.raises(ValueError, match="cover_letter"):
        Application.submit(
            candidate_id=uuid4(),
            job_posting_id=uuid4(),
            cover_letter="   ",
        )


def test_withdraw_application_changes_status():
    application = Application.submit(candidate_id=uuid4(), job_posting_id=uuid4())

    application.withdraw()

    assert application.status == ApplicationStatus.WITHDRAWN
