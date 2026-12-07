from datetime import datetime
from uuid import UUID

from app.application.job_search.ports import JobPostingRepository
from app.domain.job_search.entities import JobPosting


class InMemoryJobPostingRepository(JobPostingRepository):
    def __init__(self, postings: list[JobPosting] | None = None) -> None:
        self._postings = {posting.id: posting for posting in postings if posting.id is not None} if postings else {}

    def add(self, posting: JobPosting) -> None:
        if posting.id is None:
            raise ValueError("JobPosting must have an id for this fake")
        self._postings[posting.id] = posting

    async def get_by_external_id(self, external_id: str, source: str) -> JobPosting | None:
        return next(
            (
                posting
                for posting in self._postings.values()
                if posting.external_id == external_id and posting.source == source
            ),
            None,
        )

    async def get_by_id(self, job_posting_id: UUID) -> JobPosting | None:
        return self._postings.get(job_posting_id)

    async def search(
        self,
        *,
        query: str | None = None,
        location: str | None = None,
        limit: int = 20,
    ) -> list[JobPosting]:
        return list(self._postings.values())[:limit]

    async def upsert(self, job_posting: JobPosting) -> JobPosting:
        if job_posting.id is None:
            raise ValueError("JobPosting must have an id for this fake")
        self._postings[job_posting.id] = job_posting
        return job_posting

    async def soft_delete(self, job_posting_id: UUID, deleted_at: datetime) -> bool:
        posting = self._postings[job_posting_id]
        if posting.is_deleted:
            return False
        return True

    async def restore(self, job_posting_id: UUID) -> bool:
        posting = self._postings[job_posting_id]
        if not posting.is_deleted:
            return False
        return True

    async def list_by_candidate(self, candidate_id: UUID, limit: int = 50, offset: int = 0) -> list[JobPosting]:
        return list(self._postings.values())[offset : offset + limit]

    async def count_new_since_last_search(self, candidate_id: UUID) -> int:
        return 0
