from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.domain.common.deletion import DeletionInfo
from app.domain.common.exceptions import ForbiddenError
from app.domain.users.entities import Candidate, CandidateRole
from app.domain.users.value_objects import Email
from app.infrastructure.ai.job_posting_index_authorizer import AdminJobPostingIndexAuthorizer


def make_admin(*, is_active: bool = True, is_deleted: bool = False) -> Candidate:
    return Candidate(
        id=uuid4(),
        email=Email.from_raw("admin@example.com"),
        role=CandidateRole.ADMIN,
        is_active=is_active,
        deletion=(
            DeletionInfo(is_deleted=True, deleted_at=datetime.now(UTC))
            if is_deleted
            else DeletionInfo()
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("is_active", "is_deleted"),
    [(False, False), (True, True)],
)
async def test_inactive_or_deleted_admin_cannot_index(is_active: bool, is_deleted: bool):
    actor = make_admin(is_active=is_active, is_deleted=is_deleted)
    users = AsyncMock()
    users.get_by_id.return_value = actor

    with pytest.raises(ForbiddenError, match="job_posting_index_forbidden"):
        await AdminJobPostingIndexAuthorizer(users).authorize(actor.id, uuid4())
