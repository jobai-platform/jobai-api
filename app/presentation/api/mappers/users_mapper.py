from uuid import UUID

from app.core.config import settings
from app.domain.users.entities import Candidate, CandidateRole
from app.domain.users.value_objects import Email
from app.presentation.api.v1.schemas.users import UserRead, UserUpdate


def to_candidate_read(candidate: Candidate) -> UserRead:
    return UserRead(
        id=candidate.id,
        email=str(candidate.email),
        username=candidate.username,
        first_name=candidate.first_name,
        last_name=candidate.last_name,
        linkedin_id=candidate.linkedin_id,
        avatar_url=_to_avatar_read_url(candidate),
        role=candidate.role,
        is_active=candidate.is_active,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
    )


def _to_avatar_read_url(candidate: Candidate) -> str | None:
    if not candidate.avatar_url:
        return None
    if f"/{settings.S3_BUCKET_AVATARS}/" in candidate.avatar_url:
        return f"/api/v1/users/{candidate.id}/avatar"
    return candidate.avatar_url


def to_domain_candidate(payload: UserUpdate, user_id: UUID) -> Candidate:
    """
    Mapper API → Domain (partial update).
    Only fields explicitly provided are set; others stay None so
    repo.update() can merge safely.
    """
    data = payload.model_dump(exclude_unset=True)

    email_vo = None
    if "email" in data and data["email"] is not None:
        email_vo = Email.from_raw(str(data["email"]))

    role_raw = data.get("role")
    role = CandidateRole(role_raw) if role_raw is not None else None

    return Candidate(
        id=user_id,
        email=email_vo,
        username=data.get("username"),
        first_name=data.get("first_name"),
        last_name=data.get("last_name"),
        role=role,
        is_active=data.get("is_active"),
    )
