from uuid import UUID

from app.application.job_search.ports import JobPostingLifecycleAuthorizer
from app.application.users.ports import BusinessAccountRepository, UserRepository
from app.domain.common.exceptions import ForbiddenError
from app.domain.job_search.entities import JobPosting
from app.domain.users.entities import CandidateRole


class BusinessAccountJobPostingLifecycleAuthorizer(JobPostingLifecycleAuthorizer):
    """Authorize JobPosting deletion and restoration for owner or admin."""

    def __init__(
        self,
        user_repository: UserRepository,
        business_account_repository: BusinessAccountRepository,
    ) -> None:
        self._user_repository = user_repository
        self._business_account_repository = business_account_repository

    async def authorize(self, actor_id: UUID, job_posting: JobPosting) -> None:
        actor = await self._user_repository.get_by_id(actor_id)
        if actor is None or not actor.is_active or actor.deletion.is_deleted:
            raise ForbiddenError(
                code="job_posting_lifecycle_forbidden",
                details="Only the JobPosting owner or an administrator may change its lifecycle.",
            )
        if actor.role == CandidateRole.ADMIN:
            return
        if job_posting.business_account_id is None:
            raise ForbiddenError(
                code="job_posting_lifecycle_forbidden",
                details="Only the JobPosting owner or an administrator may change its lifecycle.",
            )
        account = await self._business_account_repository.get_by_id(job_posting.business_account_id)
        if account is None or not account.is_active or account.owner_user_id != actor_id:
            raise ForbiddenError(
                code="job_posting_lifecycle_forbidden",
                details="Only the JobPosting owner or an administrator may change its lifecycle.",
            )
