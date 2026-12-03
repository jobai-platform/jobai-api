from uuid import UUID

from app.application.ai_analysis.ports import JobPostingIndexAuthorizer
from app.application.users.ports import UserRepository
from app.domain.common.exceptions import ForbiddenError
from app.domain.users.entities import CandidateRole


class AdminJobPostingIndexAuthorizer(JobPostingIndexAuthorizer):
    """Current ingestion policy until BusinessAccount ownership is modeled."""

    def __init__(self, user_repository: UserRepository) -> None:
        self._user_repository = user_repository

    async def authorize(self, actor_id: UUID, job_posting_id: UUID) -> None:
        actor = await self._user_repository.get_by_id(actor_id)
        if (
            actor is None
            or actor.role != CandidateRole.ADMIN
            or not actor.is_active
            or actor.deletion.is_deleted
        ):
            raise ForbiddenError(
                code="job_posting_index_forbidden",
                details="Only an authorized ingestion actor may index a JobPosting.",
            )
