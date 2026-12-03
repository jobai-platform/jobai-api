from fastapi import UploadFile

MAX_MULTIPART_OVERHEAD_BYTES = 1024 * 1024


class UploadTooLargeError(ValueError):
    pass


def reject_oversized_request(content_length: str | None, max_bytes: int) -> None:
    if content_length is None:
        return
    try:
        length = int(content_length)
    except ValueError:
        return
    if length > max_bytes + MAX_MULTIPART_OVERHEAD_BYTES:
        raise UploadTooLargeError


async def read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0

    while True:
        chunk = await upload.read(min(64 * 1024, max_bytes - total + 1))
        if not chunk:
            return b"".join(chunks)
        total += len(chunk)
        if total > max_bytes:
            raise UploadTooLargeError
        chunks.append(chunk)
