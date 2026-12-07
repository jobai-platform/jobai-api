from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.users.ports import BusinessAccountRepository
from app.domain.users.entities import BusinessAccount
from app.infrastructure.persistence.models.business_account import BusinessAccountModel


def _to_domain(model: BusinessAccountModel) -> BusinessAccount:
    return BusinessAccount(
        id=model.id,
        name=model.name,
        owner_user_id=model.owner_user_id,
        is_active=model.is_active,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class BusinessAccountSQLAlchemyRepository(BusinessAccountRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, business_account_id: UUID) -> BusinessAccount | None:
        result = await self._session.execute(
            select(BusinessAccountModel).where(BusinessAccountModel.id == business_account_id)
        )
        model = result.scalar_one_or_none()
        return _to_domain(model) if model else None
