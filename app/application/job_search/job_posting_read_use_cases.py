from uuid import UUID

from app.application.job_search.ports import JobPostingLifecycleAuthorizer, JobPostingRepository
from app.domain.common.exceptions import ForbiddenError, NotFoundError
from app.domain.job_search.entities import JobPosting


class GetJobPostingUseCase:
    """Read a JobPosting, including deleted rows for its owner or an admin."""

    def __init__(
        self,
        *,
        job_posting_repo: JobPostingRepository,
        authorizer: JobPostingLifecycleAuthorizer,
    ) -> None:
        self._job_posting_repo = job_posting_repo
        self._authorizer = authorizer

    async def execute(self, job_posting_id: UUID, *, actor_id: UUID) -> JobPosting:
        job_posting = await self._job_posting_repo.get_by_id(job_posting_id)
        if job_posting is None:
            raise NotFoundError(
                code="job_posting_not_found",
                details=f"JobPosting {job_posting_id} not found.",
            )

        if job_posting.is_deleted:
            try:
                await self._authorizer.authorize(actor_id, job_posting)
            except ForbiddenError as exc:
                raise NotFoundError(
                    code="job_posting_not_found",
                    details=f"JobPosting {job_posting_id} not found.",
                ) from exc

        return job_posting
