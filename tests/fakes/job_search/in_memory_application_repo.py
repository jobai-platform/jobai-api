from uuid import UUID

from app.application.job_search.ports import ApplicationRepository
from app.domain.job_search.application import Application


class InMemoryApplicationRepository(ApplicationRepository):
    def __init__(self) -> None:
        self._applications: dict[UUID, Application] = {}

    async def create(self, application: Application) -> Application:
        self._applications[application.id] = application
        return application

    async def get_by_id(self, application_id: UUID) -> Application | None:
        return self._applications.get(application_id)

    async def get_by_candidate_and_job(
        self,
        candidate_id: UUID,
        job_posting_id: UUID,
    ) -> Application | None:
        return next(
            (
                application
                for application in self._applications.values()
                if application.candidate_id == candidate_id and application.job_posting_id == job_posting_id
            ),
            None,
        )

    async def list_by_candidate(self, candidate_id: UUID) -> list[Application]:
        return [application for application in self._applications.values() if application.candidate_id == candidate_id]
