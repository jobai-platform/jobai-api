from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.application.job_search.application_use_cases import CreateApplicationCommand
from app.core.dependency import (
    CreateApplicationDep,
    GetApplicationDep,
    ListCandidateApplicationsDep,
)
from app.presentation.api.v1.schemas.job_search import (
    ApplicationResponse,
    CreateApplicationRequest,
)
from app.presentation.security.deps import get_current_user_id

router = APIRouter(prefix="/applications", tags=["Applications"])
CurrentUserIdDep = Annotated[UUID, Depends(get_current_user_id)]


@router.post("/", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    body: CreateApplicationRequest,
    current_user_id: CurrentUserIdDep,
    use_case: CreateApplicationDep,
) -> ApplicationResponse:
    application = await use_case.execute(
        CreateApplicationCommand(
            candidate_id=current_user_id,
            job_posting_id=body.job_posting_id,
            cover_letter=body.cover_letter,
        ),
        current_user_id=current_user_id,
    )
    return ApplicationResponse.from_domain(application)


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: UUID,
    current_user_id: CurrentUserIdDep,
    use_case: GetApplicationDep,
) -> ApplicationResponse:
    application = await use_case.execute(application_id, current_user_id=current_user_id)
    return ApplicationResponse.from_domain(application)


@router.get("/candidate/{candidate_id}", response_model=list[ApplicationResponse])
async def list_candidate_applications(
    candidate_id: UUID,
    current_user_id: CurrentUserIdDep,
    use_case: ListCandidateApplicationsDep,
) -> list[ApplicationResponse]:
    applications = await use_case.execute(
        candidate_id=candidate_id,
        current_user_id=current_user_id,
    )
    return [ApplicationResponse.from_domain(application) for application in applications]
