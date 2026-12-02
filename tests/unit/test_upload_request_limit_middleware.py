import pytest

from app.application.users.avatar_use_cases import MAX_AVATAR_SIZE_BYTES
from app.application.users.cv_use_cases import MAX_CV_SIZE_BYTES
from app.presentation.middlewares.upload_request_limit import UploadRequestLimitMiddleware
from app.presentation.upload_limits import MAX_MULTIPART_OVERHEAD_BYTES


async def _echo_app(scope, receive, send):
    while True:
        message = await receive()
        if not message.get("more_body"):
            break
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


async def _run_middleware(path, headers, messages):
    received = 0

    async def receive():
        nonlocal received
        received += 1
        return messages.pop(0)

    sent = []

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": path,
        "headers": [(key.lower().encode(), value.encode()) for key, value in headers.items()],
    }
    await UploadRequestLimitMiddleware(_echo_app)(scope, receive, send)
    return sent, received


@pytest.mark.asyncio
async def test_upload_request_limit_rejects_oversized_content_length_before_receive():
    sent, received = await _run_middleware(
        "/api/v1/candidates/me/cv",
        {"content-length": str(MAX_CV_SIZE_BYTES + MAX_MULTIPART_OVERHEAD_BYTES + 1)},
        [],
    )

    assert sent[0]["status"] == 413
    assert received == 0


@pytest.mark.asyncio
async def test_upload_request_limit_rejects_chunked_body_above_route_limit():
    limit = MAX_AVATAR_SIZE_BYTES + MAX_MULTIPART_OVERHEAD_BYTES
    sent, _ = await _run_middleware(
        "/api/v1/users/me/avatar",
        {},
        [
            {"type": "http.request", "body": b"x" * limit, "more_body": True},
            {"type": "http.request", "body": b"x", "more_body": False},
        ],
    )

    assert sent[0]["status"] == 413


@pytest.mark.asyncio
async def test_upload_request_limit_does_not_apply_to_other_routes():
    sent, received = await _run_middleware(
        "/api/v1/users/me",
        {},
        [{"type": "http.request", "body": b"ok", "more_body": False}],
    )

    assert sent[0]["status"] == 200
    assert received == 1
