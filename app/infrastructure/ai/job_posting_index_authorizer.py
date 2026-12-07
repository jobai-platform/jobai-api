from uuid import UUID

from app.application.ai_analysis.ports import JobPostingIndexAuthorizer
from app.application.job_search.ports import JobPostingRepository
from app.application.users.ports import BusinessAccountRepository, UserRepository
from app.domain.common.exceptions import ForbiddenError, NotFoundError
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


class BusinessAccountJobPostingIndexAuthorizer(JobPostingIndexAuthorizer):
    def __init__(
        self,
        user_repository: UserRepository,
        business_account_repository: BusinessAccountRepository,
        job_posting_repository: JobPostingRepository,
    ) -> None:
        self._user_repository = user_repository
        self._business_account_repository = business_account_repository
        self._job_posting_repository = job_posting_repository

    async def authorize(self, actor_id: UUID, job_posting_id: UUID) -> None:
        actor = await self._user_repository.get_by_id(actor_id)
        job_posting = await self._job_posting_repository.get_by_id(job_posting_id)
        if job_posting is None:
            raise NotFoundError(
                code="job_posting_not_found",
                details=f"JobPosting {job_posting_id} not found.",
            )
        if job_posting.business_account_id is None:
            raise ForbiddenError(
                code="job_posting_index_forbidden",
                details="JobPosting is not associated with a BusinessAccount.",
            )

        account = await self._business_account_repository.get_by_id(job_posting.business_account_id)
        if (
            actor is None
            or actor.role != CandidateRole.ADMIN
            or not actor.is_active
            or actor.deletion.is_deleted
            or account is None
            or not account.is_active
            or account.owner_user_id != actor_id
        ):
            raise ForbiddenError(
                code="job_posting_index_forbidden",
                details="Only the authorized BusinessAccount owner may index this JobPosting.",
            )
