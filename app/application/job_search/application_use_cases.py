from dataclasses import dataclass
from uuid import UUID

from app.application.job_search.ports import ApplicationRepository, JobPostingRepository
from app.domain.common.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.domain.job_search.application import Application


def _ensure_candidate_access(candidate_id: UUID, current_user_id: UUID) -> None:
    if candidate_id != current_user_id:
        raise ForbiddenError(
            code="candidate_access_forbidden",
            details="Candidates may only access their own Applications.",
        )


@dataclass(frozen=True, slots=True)
class CreateApplicationCommand:
    candidate_id: UUID
    job_posting_id: UUID
    cover_letter: str | None = None


class CreateApplicationUseCase:
    def __init__(
        self,
        *,
        job_posting_repo: JobPostingRepository,
        application_repo: ApplicationRepository,
    ) -> None:
        self._job_posting_repo = job_posting_repo
        self._application_repo = application_repo

    async def execute(
        self,
        command: CreateApplicationCommand,
        *,
        current_user_id: UUID,
    ) -> Application:
        _ensure_candidate_access(command.candidate_id, current_user_id)

        job_posting = await self._job_posting_repo.get_by_id(command.job_posting_id)
        if job_posting is None:
            raise NotFoundError(
                code="job_posting_not_found",
                details=f"JobPosting {command.job_posting_id} not found.",
            )
        if job_posting.is_deleted:
            raise ConflictError(
                code="job_posting_deleted",
                details="Applications cannot be created for a deleted JobPosting.",
            )

        existing = await self._application_repo.get_by_candidate_and_job(
            command.candidate_id,
            command.job_posting_id,
        )
        if existing is not None:
            raise ConflictError(
                code="application_already_exists",
                details="Candidate already has an Application for this JobPosting.",
            )

        if job_posting.id is None:
            raise NotFoundError(
                code="job_posting_not_found",
                details=f"JobPosting {command.job_posting_id} not found.",
            )
        application = Application.submit(
            candidate_id=command.candidate_id,
            job_posting_id=job_posting.id,
            cover_letter=command.cover_letter,
        )
        return await self._application_repo.create(application)


class GetApplicationUseCase:
    def __init__(
        self,
        application_repo: ApplicationRepository,
        job_posting_repo: JobPostingRepository | None = None,
    ) -> None:
        self._application_repo = application_repo
        self._job_posting_repo = job_posting_repo

    async def execute(self, application_id: UUID, *, current_user_id: UUID) -> Application:
        application = await self._application_repo.get_by_id(application_id)
        if application is None:
            raise NotFoundError(
                code="application_not_found",
                details=f"Application {application_id} not found.",
            )
        _ensure_candidate_access(application.candidate_id, current_user_id)
        await _mark_deleted_job_posting(application, self._job_posting_repo)
        return application


class ListCandidateApplicationsUseCase:
    def __init__(
        self,
        application_repo: ApplicationRepository,
        job_posting_repo: JobPostingRepository | None = None,
    ) -> None:
        self._application_repo = application_repo
        self._job_posting_repo = job_posting_repo

    async def execute(
        self,
        *,
        candidate_id: UUID,
        current_user_id: UUID,
    ) -> list[Application]:
        _ensure_candidate_access(candidate_id, current_user_id)
        applications = await self._application_repo.list_by_candidate(candidate_id)
        for application in applications:
            await _mark_deleted_job_posting(application, self._job_posting_repo)
        return applications


async def _mark_deleted_job_posting(
    application: Application,
    job_posting_repo: JobPostingRepository | None,
) -> None:
    if job_posting_repo is None:
        return
    job_posting = await job_posting_repo.get_by_id(application.job_posting_id)
    if job_posting is not None and job_posting.deleted_at is not None:
        application.mark_job_posting_deleted(job_posting.deleted_at)
