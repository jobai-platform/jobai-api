import io
from unittest.mock import AsyncMock
import uuid

import pytest

from app.application.storage.ports import UploadedFile
from app.application.users.use_cases import UserService
from app.core.dependency import get_user_service
from app.main import app

_PNG = b"\x89PNG\r\n\x1a\nfake-png"


@pytest.mark.asyncio
async def test_get_me_returns_401_without_authentication(client):
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert "detail" in response.json()


@pytest.mark.asyncio
async def test_get_me_returns_404_for_nonexistent_user(client, jwt_service):
    token = jwt_service.create_access_token(
        subject=str(uuid.uuid4()),
        extra={"role": "user", "email": "ghost@example.com"},
    )

    response = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found.",
        "code": "user_not_found",
    }


@pytest.mark.asyncio
async def test_get_me_returns_current_user(client, create_user_in_db, jwt_service):
    user = await create_user_in_db(
        email="me@example.com",
        password="securepassword",
        role="user",
    )

    token = jwt_service.create_access_token(
        subject=str(user.id),
        extra={"role": "user", "email": user.email},
    )

    response = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(user.id)
    assert data["email"] == "me@example.com"


@pytest.mark.asyncio
async def test_update_me_allows_candidate_to_change_personal_data(client, create_user_in_db, jwt_service):
    user = await create_user_in_db(
        email="update-me@example.com",
        password="securepassword",
        first_name="Ada",
        last_name="Lovelace",
        username="ada.lovelace",
        role="user",
    )
    token = jwt_service.create_access_token(
        subject=str(user.id),
        extra={"role": "user", "email": user.email},
    )

    response = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "first_name": "Ada",
            "last_name": "Byron",
            "username": "ada.byron",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(user.id)
    assert data["last_name"] == "Byron"
    assert data["username"] == "ada.byron"

    refreshed = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert refreshed.status_code == 200
    assert refreshed.json()["last_name"] == "Byron"


@pytest.mark.asyncio
async def test_update_me_does_not_allow_target_user_id_override(client, create_user_in_db, jwt_service):
    user = await create_user_in_db(email="self@example.com", password="securepassword", role="user")
    other_user = await create_user_in_db(email="other@example.com", password="securepassword", role="user")
    token = jwt_service.create_access_token(
        subject=str(user.id),
        extra={"role": "user", "email": user.email},
    )

    response = await client.patch(
        f"/api/v1/users/{other_user.id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"last_name": "Changed"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "insufficient_permissions"


@pytest.mark.asyncio
async def test_upload_my_avatar_returns_201(client, create_user_in_db, jwt_service):
    user = await create_user_in_db(email="avatar-me@example.com", password="securepassword")
    token = jwt_service.create_access_token(subject=str(user.id), extra={"role": "user", "email": user.email})
    fake_service = AsyncMock(spec=UserService)
    fake_service.upload_avatar.return_value = UploadedFile(
        key=f"avatars/{user.id}/avatar.png",
        url="http://localhost:9000/jobai-avatars/avatars/avatar.png",
        size=len(_PNG),
        content_type="image/png",
    )
    app.dependency_overrides[get_user_service] = lambda: fake_service

    response = await client.post(
        "/api/v1/users/me/avatar",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("avatar.png", io.BytesIO(_PNG), "image/png")},
    )

    app.dependency_overrides.pop(get_user_service, None)

    assert response.status_code == 201
    assert response.json()["content_type"] == "image/png"


@pytest.mark.asyncio
async def test_upload_my_avatar_rejects_invalid_file(client, create_user_in_db, jwt_service):
    user = await create_user_in_db(email="avatar-invalid@example.com", password="securepassword")
    token = jwt_service.create_access_token(subject=str(user.id), extra={"role": "user", "email": user.email})
    fake_service = AsyncMock(spec=UserService)
    from app.domain.common.exceptions import BadRequestError

    fake_service.upload_avatar.side_effect = BadRequestError(code="invalid_file_type", details="unsupported")
    app.dependency_overrides[get_user_service] = lambda: fake_service

    response = await client.post(
        "/api/v1/users/me/avatar",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("avatar.gif", io.BytesIO(b"GIF89a"), "image/gif")},
    )

    app.dependency_overrides.pop(get_user_service, None)

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_upload_my_avatar_returns_413_before_use_case_for_oversized_file(client, create_user_in_db, jwt_service):
    user = await create_user_in_db(email="avatar-too-large@example.com", password="securepassword")
    token = jwt_service.create_access_token(subject=str(user.id), extra={"role": "user", "email": user.email})
    fake_service = AsyncMock(spec=UserService)
    app.dependency_overrides[get_user_service] = lambda: fake_service

    response = await client.post(
        "/api/v1/users/me/avatar",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("avatar.png", io.BytesIO(b"x" * (5 * 1024 * 1024 + 1)), "image/png")},
    )

    app.dependency_overrides.pop(get_user_service, None)

    assert response.status_code == 413
    fake_service.upload_avatar.assert_not_awaited()
