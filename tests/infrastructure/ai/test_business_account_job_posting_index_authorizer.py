from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.domain.common.deletion import DeletionInfo
from app.domain.common.exceptions import ForbiddenError
from app.domain.users.entities import BusinessAccount, Candidate, CandidateRole
from app.domain.users.value_objects import Email
from app.infrastructure.ai.job_posting_index_authorizer import (
    BusinessAccountJobPostingIndexAuthorizer,
)


def make_candidate(user_id, *, role=CandidateRole.ADMIN, is_active=True, deleted=False):
    return Candidate(
        id=user_id,
        email=Email.from_raw(f"{user_id}@example.com"),
        role=role,
        is_active=is_active,
        deletion=DeletionInfo(is_deleted=deleted, deleted_at=datetime.now(UTC) if deleted else None),
    )


class FakeUserRepository:
    def __init__(self, users):
        self.users = users

    async def get_by_id(self, user_id):
        return self.users.get(user_id)


class FakeBusinessAccountRepository:
    def __init__(self, accounts):
        self.accounts = accounts

    async def get_by_id(self, account_id):
        return self.accounts.get(account_id)


class FakeJobPostingRepository:
    def __init__(self, job_posting):
        self.job_posting = job_posting

    async def get_by_id(self, job_posting_id):
        return self.job_posting if self.job_posting and self.job_posting.id == job_posting_id else None


@pytest.mark.asyncio
async def test_business_account_owner_can_index_its_job_posting():
    owner_id = uuid4()
    account_id = uuid4()
    job_id = uuid4()
    account = BusinessAccount(id=account_id, name="Acme", owner_user_id=owner_id)
    job = type("JobPostingStub", (), {"id": job_id, "business_account_id": account_id})()

    authorizer = BusinessAccountJobPostingIndexAuthorizer(
        user_repository=FakeUserRepository({owner_id: make_candidate(owner_id)}),
        business_account_repository=FakeBusinessAccountRepository({account_id: account}),
        job_posting_repository=FakeJobPostingRepository(job),
    )

    await authorizer.authorize(owner_id, job_id)


@pytest.mark.asyncio
async def test_admin_who_does_not_own_business_account_cannot_index_job_posting():
    owner_id = uuid4()
    actor_id = uuid4()
    account_id = uuid4()
    job_id = uuid4()
    account = BusinessAccount(id=account_id, name="Acme", owner_user_id=owner_id)
    job = type("JobPostingStub", (), {"id": job_id, "business_account_id": account_id})()

    authorizer = BusinessAccountJobPostingIndexAuthorizer(
        user_repository=FakeUserRepository({actor_id: make_candidate(actor_id)}),
        business_account_repository=FakeBusinessAccountRepository({account_id: account}),
        job_posting_repository=FakeJobPostingRepository(job),
    )

    with pytest.raises(ForbiddenError, match="job_posting_index_forbidden"):
        await authorizer.authorize(actor_id, job_id)
