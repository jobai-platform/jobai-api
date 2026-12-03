from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.job_search.ports import ApplicationRepository
from app.domain.common.exceptions import ConflictError
from app.domain.job_search.application import Application, ApplicationStatus
from app.infrastructure.persistence.models.application import ApplicationModel


def _to_domain(model: ApplicationModel) -> Application:
    return Application(
        id=model.id,
        candidate_id=model.candidate_id,
        job_posting_id=model.job_posting_id,
        status=ApplicationStatus(model.status),
        cover_letter=model.cover_letter,
        created_at=model.created_at,
    )


class ApplicationSQLAlchemyRepository(ApplicationRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, application: Application) -> Application:
        model = ApplicationModel(
            id=application.id,
            candidate_id=application.candidate_id,
            job_posting_id=application.job_posting_id,
            status=application.status.value,
            cover_letter=application.cover_letter,
            created_at=application.created_at,
        )
        try:
            async with self._session.begin_nested():
                self._session.add(model)
                await self._session.flush()
        except IntegrityError as exc:
            existing = await self.get_by_candidate_and_job(
                application.candidate_id,
                application.job_posting_id,
            )
            if existing is not None:
                raise ConflictError(
                    code="application_already_exists",
                    details="Candidate already has an Application for this JobPosting.",
                ) from exc
            raise
        await self._session.refresh(model)
        return _to_domain(model)

    async def get_by_id(self, application_id: UUID) -> Application | None:
        result = await self._session.execute(
            select(ApplicationModel).where(ApplicationModel.id == application_id)
        )
        model = result.scalar_one_or_none()
        return _to_domain(model) if model else None

    async def get_by_candidate_and_job(
        self,
        candidate_id: UUID,
        job_posting_id: UUID,
    ) -> Application | None:
        result = await self._session.execute(
            select(ApplicationModel).where(
                ApplicationModel.candidate_id == candidate_id,
                ApplicationModel.job_posting_id == job_posting_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_domain(model) if model else None

    async def list_by_candidate(self, candidate_id: UUID) -> list[Application]:
        result = await self._session.execute(
            select(ApplicationModel)
            .where(ApplicationModel.candidate_id == candidate_id)
            .order_by(ApplicationModel.created_at.desc())
        )
        return [_to_domain(model) for model in result.scalars().all()]
