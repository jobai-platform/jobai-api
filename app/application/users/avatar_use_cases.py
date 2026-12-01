from __future__ import annotations

from dataclasses import dataclass
import logging
from uuid import UUID, uuid4

from app.application.storage.ports import DownloadedFile, StorageGateway, UploadedFile
from app.application.users.ports import UserRepository
from app.domain.common.exceptions import BadRequestError, NotFoundError
from app.domain.users.entities import Candidate

logger = logging.getLogger(__name__)

AVATAR_BUCKET = "jobai-avatars"
MAX_AVATAR_SIZE_BYTES = 5 * 1024 * 1024
_MIME_TO_EXTENSION = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


@dataclass(frozen=True)
class UploadAvatarCommand:
    user_id: UUID
    content_type: str
    data: bytes


class UploadAvatarUseCase:
    def __init__(
        self,
        user_repository: UserRepository,
        storage: StorageGateway,
        bucket: str = AVATAR_BUCKET,
    ) -> None:
        self._user_repository = user_repository
        self._storage = storage
        self._bucket = bucket

    async def execute(self, command: UploadAvatarCommand) -> UploadedFile:
        user = await self._user_repository.get_by_id(command.user_id)
        if user is None:
            raise NotFoundError(code="user_not_found", details="User not found")

        _validate_avatar(command.content_type, command.data)
        extension = _MIME_TO_EXTENSION[command.content_type]
        key = f"avatars/{command.user_id}/{uuid4()}.{extension}"
        previous_url = user.avatar_url

        uploaded = await self._storage.upload(
            bucket=self._bucket,
            key=key,
            data=command.data,
            content_type=command.content_type,
        )

        updated = Candidate(id=user.id, email=user.email, avatar_url=uploaded.url)
        await self._user_repository.update(user.id, updated)

        previous_key = _extract_storage_key(previous_url, self._bucket) if previous_url else None
        if previous_key:
            await self._storage.delete(bucket=self._bucket, key=previous_key)

        logger.info("UploadAvatar: user_id=%s key=%s size=%d", user.id, key, uploaded.size)
        return uploaded


class DownloadAvatarUseCase:
    def __init__(
        self,
        user_repository: UserRepository,
        storage: StorageGateway,
        bucket: str = AVATAR_BUCKET,
    ) -> None:
        self._user_repository = user_repository
        self._storage = storage
        self._bucket = bucket

    async def execute(self, user_id: UUID) -> DownloadedFile:
        user = await self._user_repository.get_by_id(user_id)
        if user is None or not user.avatar_url:
            raise NotFoundError(code="avatar_not_found", details="Avatar not found")

        key = _extract_storage_key(user.avatar_url, self._bucket)
        if key is None:
            raise NotFoundError(code="avatar_not_found", details="Avatar not found")
        return await self._storage.download(bucket=self._bucket, key=key)


def _validate_avatar(content_type: str, data: bytes) -> None:
    if not data:
        raise BadRequestError(code="invalid_file", details="File is empty")
    if len(data) > MAX_AVATAR_SIZE_BYTES:
        raise BadRequestError(code="file_too_large", details="Avatar exceeds 5 MB limit")
    if content_type not in _MIME_TO_EXTENSION:
        raise BadRequestError(
            code="invalid_file_type",
            details="Only JPEG, PNG, and WebP images are accepted",
        )

    signatures = {
        "image/jpeg": data.startswith(b"\xff\xd8\xff"),
        "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
    }
    if not signatures[content_type]:
        raise BadRequestError(code="invalid_file", details="File content does not match its type")


def _extract_storage_key(url: str, bucket: str) -> str | None:
    marker = f"/{bucket}/"
    return url.split(marker, 1)[1] if marker in url else None
