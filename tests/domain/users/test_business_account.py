from uuid import uuid4

from app.domain.users.entities import BusinessAccount


def test_business_account_has_a_persistent_owner():
    owner_id = uuid4()
    account = BusinessAccount(id=uuid4(), name="Acme", owner_user_id=owner_id)

    assert account.owner_user_id == owner_id
    assert account.is_active is True
