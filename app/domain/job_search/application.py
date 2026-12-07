from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4


class ApplicationStatus(StrEnum):
    SUBMITTED = "submitted"
    WITHDRAWN = "withdrawn"
    REJECTED = "rejected"
    HIRED = "hired"


@dataclass(slots=True)
class Application:
    id: UUID
    candidate_id: UUID
    job_posting_id: UUID
    status: ApplicationStatus
    cover_letter: str | None = None
    created_at: datetime | None = None
    job_posting_deleted_at: datetime | None = None

    @property
    def is_job_posting_deleted(self) -> bool:
        return self.job_posting_deleted_at is not None

    def mark_job_posting_deleted(self, deleted_at: datetime) -> None:
        self.job_posting_deleted_at = deleted_at

    @classmethod
    def submit(
        cls,
        *,
        candidate_id: UUID,
        job_posting_id: UUID,
        cover_letter: str | None = None,
    ) -> "Application":
        if not isinstance(candidate_id, UUID) or not isinstance(job_posting_id, UUID):
            raise ValueError("Application requires valid Candidate and JobPosting identifiers")
        if cover_letter is not None and not cover_letter.strip():
            raise ValueError("cover_letter cannot be blank")

        return cls(
            id=uuid4(),
            candidate_id=candidate_id,
            job_posting_id=job_posting_id,
            status=ApplicationStatus.SUBMITTED,
            cover_letter=cover_letter.strip() if cover_letter else None,
            created_at=datetime.now(UTC),
        )

    def withdraw(self) -> None:
        if self.status != ApplicationStatus.SUBMITTED:
            raise ValueError("Only submitted Applications can be withdrawn")
        self.status = ApplicationStatus.WITHDRAWN
