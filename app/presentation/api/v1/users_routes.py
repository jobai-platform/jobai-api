from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse

from app.application.users.avatar_use_cases import MAX_AVATAR_SIZE_BYTES, UploadAvatarCommand
from app.core.dependency import (
    CreateCandidateWithFreemiumDep,
    UserServiceDep,
)
from app.domain.common.exceptions import BadRequestError, NotFoundError
from app.presentation.api.mappers.users_mapper import (
    to_candidate_read as to_user_read,
    to_domain_candidate as to_domain_user,
)
from app.presentation.api.v1.schemas.users import (
    AvatarUploadResponse,
    UserCreate,
    UserRead,
    UserUpdate,
    UsersCountResponse,
)
from app.presentation.security.deps import get_current_user_id, require_admin_role
from app.presentation.upload_limits import (
    UploadTooLargeError,
    read_upload_limited,
    reject_oversized_request,
)

CurrentUserIdDep = Annotated[UserRead, Depends(get_current_user_id)]

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "",
    response_model=list[UserRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_role)],
    summary="List all users",
    description="Retrieve a list of all users in the system.",
    response_description="List of users",
)
async def list_users(
    service: UserServiceDep,
    skip: int = 0,
    limit: int = 50,
):
    """
    Endpoint to list all users with pagination.
    :param skip: Number of records to skip
    :param limit: Maximum number of records to return
    :param service: UserService instance
    :return: List of users
    """
    users = await service.list_users(skip=skip, limit=limit)
    return [to_user_read(user) for user in users]


@router.get(
    "/count",
    status_code=status.HTTP_200_OK,
    response_model=UsersCountResponse,
    dependencies=[Depends(require_admin_role)],
    summary="Get user count",
    description="Retrieve the total count of users in the system.",
    response_description="Total user count",
)
async def get_user_count(
    service: UserServiceDep,
) -> UsersCountResponse:
    """
    Endpoint to get the total count of users.
    :param service: UserService instance
    :return: Total user count
    """
    total = await service.count_users()
    return UsersCountResponse(total=total)


@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    summary="Get current user",
    description="Retrieve information about the currently authenticated user.",
    response_description="Current user information",
    responses={
        200: {"model": UserRead, "description": "Current user information"},
        404: {"description": "User not found"},
    },
)
async def get_me(
    current_user_id: CurrentUserIdDep,
    service: UserServiceDep,
):
    """
    Endpoint to get the current authenticated user's information.
    :param current_user_id: ID of the current user extracted from the JWT token
    :param service: UserService instance
    :return: User information or 404 if not found
    """
    user = await service.get_user_by_id(user_id=current_user_id)
    if not user:
        raise NotFoundError(
            code="user_not_found",
            details="User not found.",
        )
    return to_user_read(user)


@router.patch(
    "/me",
    status_code=status.HTTP_200_OK,
    summary="Update current user",
    description="Update personal data for the currently authenticated user.",
    response_model=UserRead,
)
async def update_me(
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    payload: UserUpdate,
    service: UserServiceDep,
) -> UserRead:
    updated_user = await service.update_user(
        user_id=current_user_id,
        partial_candidate=to_domain_user(payload, user_id=current_user_id),
    )
    return to_user_read(updated_user)


@router.post(
    "/me/avatar",
    response_model=AvatarUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload my avatar",
    description="Upload a JPEG, PNG, or WebP avatar (max 5 MB). Replaces the existing avatar.",
)
async def upload_my_avatar(
    file: UploadFile,
    request: Request,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: UserServiceDep,
) -> AvatarUploadResponse:
    try:
        reject_oversized_request(request.headers.get("content-length"), MAX_AVATAR_SIZE_BYTES)
        data = await read_upload_limited(file, MAX_AVATAR_SIZE_BYTES)
    except UploadTooLargeError:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="file_too_large",
        ) from None
    try:
        result = await service.upload_avatar(
            UploadAvatarCommand(
                user_id=current_user_id,
                content_type=file.content_type or "application/octet-stream",
                data=data,
            )
        )
    except BadRequestError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.code) from None
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.code) from None
    return AvatarUploadResponse(
        key=result.key,
        url=f"/api/v1/users/{current_user_id}/avatar",
        size=result.size,
        content_type=result.content_type,
    )


@router.get("/{user_id}/avatar", summary="Download a user avatar")
async def download_avatar(
    user_id: UUID,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: UserServiceDep,
):
    if user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    try:
        result = await service.download_avatar(user_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.code) from None
    return StreamingResponse(iter([result.data]), media_type=result.content_type)


@router.get(
    "/{user_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_role)],
    summary="Get user by ID",
    description="Retrieve a user by their ID.",
    response_description="The requested user",
    responses={
        200: {"model": UserRead, "description": "The requested user"},
        400: {"description": "Invalid user ID"},
        404: {"description": "User not found"},
    },
)
async def get_user_by_id(
    user_id: UUID,
    service: UserServiceDep,
) -> UserRead:
    user = await service.get_user_by_id(user_id=user_id)
    if not user:
        raise NotFoundError(code="user_not_found", details="User not found.")
    return to_user_read(user)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin_role)],
    summary="Create a new user",
    description="Create a new user in the system.",
    response_description="The created user",
    responses={
        201: {"model": UserRead, "description": "The created user"},
        400: {"description": "Invalid input data"},
    },
)
async def create_user(
    payload: UserCreate,
    provision_candidate: CreateCandidateWithFreemiumDep,
) -> UserRead:
    # Convert string role to CandidateRole enum
    from app.domain.users.entities import CandidateRole

    try:
        role_enum = CandidateRole(payload.role)
    except ValueError:
        # Default to USER role if invalid role provided
        role_enum = CandidateRole.USER

    user = await provision_candidate.execute(
        email=str(payload.email),
        username=payload.username,
        first_name=payload.first_name,
        last_name=payload.last_name,
        password=payload.password,
        role=role_enum,
        is_active=payload.is_active,
    )
    return to_user_read(user)


@router.patch(
    "/{user_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_role)],
    summary="Update a user",
    description="Update an existing user in the system.",
    response_description="The updated user",
    responses={
        200: {"model": UserRead, "description": "The updated user"},
        400: {"description": "Invalid input data"},
        404: {"description": "User not found"},
    },
)
async def update_user(
    user_id: UUID,
    payload: UserUpdate,
    service: UserServiceDep,
) -> UserRead:
    updated_user = await service.update_user(
        user_id=user_id, partial_candidate=to_domain_user(payload, user_id=user_id)
    )
    return to_user_read(updated_user)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin_role)],
    summary="Delete a user",
    description="Delete an existing user from the system.",
    responses={
        204: {"description": "User deleted successfully"},
        404: {"description": "User not found"},
    },
)
async def delete_user(
    user_id: UUID,
    service: UserServiceDep,
) -> Response:
    await service.delete_user(user_id=user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
