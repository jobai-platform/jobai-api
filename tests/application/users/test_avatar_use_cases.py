from uuid import uuid4

import pytest

from app.application.users.avatar_use_cases import UploadAvatarCommand, UploadAvatarUseCase
from app.domain.common.exceptions import BadRequestError, NotFoundError
from app.domain.users.entities import Candidate
from app.domain.users.value_objects import Email
from tests.fakes.storage.fake_storage_gateway import FakeStorageGateway
from tests.fakes.users.in_memory_user_repo import InMemoryUserRepository

_JPEG = b"\xff\xd8\xff\xe0fake-jpeg"
_PNG = b"\x89PNG\r\n\x1a\nfake-png"


def _candidate(*, avatar_url: str | None = None) -> Candidate:
    return Candidate(id=uuid4(), email=Email.from_raw("avatar@example.com"), avatar_url=avatar_url)


@pytest.mark.asyncio
async def test_upload_avatar_stores_image_and_updates_user() -> None:
    repository = InMemoryUserRepository()
    storage = FakeStorageGateway()
    user = _candidate()
    await repository.create(user)

    result = await UploadAvatarUseCase(repository, storage).execute(
        UploadAvatarCommand(user_id=user.id, content_type="image/jpeg", data=_JPEG)
    )

    updated = await repository.get_by_id(user.id)
    assert result.content_type == "image/jpeg"
    assert result.key.startswith(f"avatars/{user.id}/")
    assert result.key.endswith(".jpg")
    assert updated is not None
    assert updated.avatar_url == result.url
    assert storage.uploads[0]["bucket"] == "jobai-avatars"


@pytest.mark.asyncio
async def test_upload_avatar_deletes_previous_object() -> None:
    repository = InMemoryUserRepository()
    storage = FakeStorageGateway()
    user = _candidate(avatar_url=f"http://localhost:9000/jobai-avatars/avatars/{uuid4()}/old.png")
    await repository.create(user)

    await UploadAvatarUseCase(repository, storage).execute(
        UploadAvatarCommand(user_id=user.id, content_type="image/png", data=_PNG)
    )

    assert storage.deletes == [
        {
            "bucket": "jobai-avatars",
            "key": user.avatar_url.split("/jobai-avatars/", 1)[1],
        }
    ]


@pytest.mark.asyncio
async def test_upload_avatar_rejects_unsupported_content_type() -> None:
    repository = InMemoryUserRepository()
    storage = FakeStorageGateway()
    user = _candidate()
    await repository.create(user)

    with pytest.raises(BadRequestError, match="invalid_file_type"):
        await UploadAvatarUseCase(repository, storage).execute(
            UploadAvatarCommand(user_id=user.id, content_type="image/gif", data=b"GIF89a")
        )


@pytest.mark.asyncio
async def test_upload_avatar_rejects_mismatched_file_signature() -> None:
    repository = InMemoryUserRepository()
    storage = FakeStorageGateway()
    user = _candidate()
    await repository.create(user)

    with pytest.raises(BadRequestError, match="invalid_file"):
        await UploadAvatarUseCase(repository, storage).execute(
            UploadAvatarCommand(user_id=user.id, content_type="image/png", data=_JPEG)
        )


@pytest.mark.asyncio
async def test_upload_avatar_raises_when_user_does_not_exist() -> None:
    with pytest.raises(NotFoundError, match="user_not_found"):
        await UploadAvatarUseCase(InMemoryUserRepository(), FakeStorageGateway()).execute(
            UploadAvatarCommand(user_id=uuid4(), content_type="image/jpeg", data=_JPEG)
        )
