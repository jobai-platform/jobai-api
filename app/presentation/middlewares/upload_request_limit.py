from collections.abc import Callable

from starlette.responses import JSONResponse

from app.application.users.avatar_use_cases import MAX_AVATAR_SIZE_BYTES
from app.application.users.cv_use_cases import MAX_CV_SIZE_BYTES
from app.presentation.upload_limits import MAX_MULTIPART_OVERHEAD_BYTES

_UPLOAD_LIMITS = {
    "/api/v1/users/me/avatar": MAX_AVATAR_SIZE_BYTES + MAX_MULTIPART_OVERHEAD_BYTES,
    "/api/v1/candidates/me/cv": MAX_CV_SIZE_BYTES + MAX_MULTIPART_OVERHEAD_BYTES,
}


class _UploadRequestTooLargeError(Exception):
    pass


class UploadRequestLimitMiddleware:
    def __init__(self, app: Callable) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http" or scope.get("path") not in _UPLOAD_LIMITS:
            await self.app(scope, receive, send)
            return

        limit = _UPLOAD_LIMITS[scope["path"]]
        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length is not None:
            try:
                if int(content_length) > limit:
                    await JSONResponse(
                        status_code=413,
                        content={"detail": "file_too_large"},
                    )(scope, receive, send)
                    return
            except ValueError:
                pass

        total = 0

        async def limited_receive() -> dict:
            nonlocal total
            message = await receive()
            if message.get("type") == "http.request":
                total += len(message.get("body", b""))
                if total > limit:
                    raise _UploadRequestTooLargeError
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _UploadRequestTooLargeError:
            await JSONResponse(
                status_code=413,
                content={"detail": "file_too_large"},
            )(scope, receive, send)
