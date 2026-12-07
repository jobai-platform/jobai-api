from datetime import UTC, datetime
import logging
from uuid import UUID

from app.application.job_search.ports import (
    JobPostingEmbeddingInvalidator,
    JobPostingLifecycleAuthorizer,
    JobPostingRepository,
)
from app.domain.common.exceptions import ConflictError, NotFoundError

logger = logging.getLogger(__name__)


class SoftDeleteJobPostingUseCase:
    def __init__(
        self,
        *,
        job_posting_repo: JobPostingRepository,
        authorizer: JobPostingLifecycleAuthorizer,
        embedding_invalidator: JobPostingEmbeddingInvalidator,
    ) -> None:
        self._job_posting_repo = job_posting_repo
        self._authorizer = authorizer
        self._embedding_invalidator = embedding_invalidator

    async def execute(
        self,
        job_posting_id: UUID,
        *,
        actor_id: UUID,
        deleted_at: datetime | None = None,
    ) -> None:
        job_posting = await self._job_posting_repo.get_by_id(job_posting_id)
        if job_posting is None:
            raise NotFoundError(
                code="job_posting_not_found",
                details=f"JobPosting {job_posting_id} not found.",
            )
        await self._authorizer.authorize(actor_id, job_posting)
        if job_posting.is_deleted:
            raise ConflictError(
                code="job_posting_already_deleted",
                details="JobPosting is already deleted.",
            )
        timestamp = deleted_at or datetime.now(UTC)
        try:
            persisted = await self._job_posting_repo.soft_delete(job_posting_id, timestamp)
            if not persisted:
                raise ConflictError(
                    code="job_posting_already_deleted",
                    details="JobPosting is already deleted.",
                )
            job_posting.soft_delete(timestamp)
            await self._embedding_invalidator.invalidate(job_posting_id)
        except Exception:
            logger.exception(
                "job_posting_lifecycle_audit action=soft_delete "
                "job_posting_id=%s actor_id=%s result=failure",
                job_posting_id,
                actor_id,
            )
            raise
        logger.info(
            "job_posting_lifecycle_audit action=soft_delete "
            "job_posting_id=%s actor_id=%s deleted_at=%s result=success",
            job_posting_id,
            actor_id,
            timestamp.isoformat(),
        )


class RestoreJobPostingUseCase:
    def __init__(
        self,
        *,
        job_posting_repo: JobPostingRepository,
        authorizer: JobPostingLifecycleAuthorizer,
    ) -> None:
        self._job_posting_repo = job_posting_repo
        self._authorizer = authorizer

    async def execute(self, job_posting_id: UUID, *, actor_id: UUID) -> None:
        job_posting = await self._job_posting_repo.get_by_id(job_posting_id)
        if job_posting is None:
            raise NotFoundError(
                code="job_posting_not_found",
                details=f"JobPosting {job_posting_id} not found.",
            )
        await self._authorizer.authorize(actor_id, job_posting)
        if not job_posting.is_deleted:
            raise ConflictError(
                code="job_posting_not_deleted",
                details="JobPosting is not deleted.",
            )
        restored_at = datetime.now(UTC)
        try:
            restored = await self._job_posting_repo.restore(job_posting_id)
            if not restored:
                raise ConflictError(
                    code="job_posting_not_deleted",
                    details="JobPosting is not deleted.",
                )
            job_posting.restore()
        except Exception:
            logger.exception(
                "job_posting_lifecycle_audit action=restore "
                "job_posting_id=%s actor_id=%s restored_at=%s result=failure",
                job_posting_id,
                actor_id,
                restored_at.isoformat(),
            )
            raise
        logger.info(
            "job_posting_lifecycle_audit action=restore "
            "job_posting_id=%s actor_id=%s restored_at=%s result=success",
            job_posting_id,
            actor_id,
            restored_at.isoformat(),
        )
