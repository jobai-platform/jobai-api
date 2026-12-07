from uuid import UUID

from app.application.ai_analysis.ports import JobPostingIndexAuthorizer
from app.domain.common.exceptions import ForbiddenError


class FakeJobPostingIndexAuthorizer(JobPostingIndexAuthorizer):
    def __init__(self, authorized_actor_id: UUID | None = None) -> None:
        self.authorized_actor_id = authorized_actor_id
        self.calls: list[tuple[UUID, UUID]] = []

    async def authorize(self, actor_id: UUID, job_posting_id: UUID) -> None:
        self.calls.append((actor_id, job_posting_id))
        if self.authorized_actor_id is not None and actor_id != self.authorized_actor_id:
            raise ForbiddenError(
                code="job_posting_index_forbidden",
                details="Only the authorized BusinessAccount owner may index this JobPosting.",
            )
