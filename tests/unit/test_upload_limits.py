import pytest

from app.presentation.upload_limits import UploadTooLargeError, read_upload_limited


class ChunkedUpload:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self.read_sizes: list[int] = []

    async def read(self, size: int = -1) -> bytes:
        self.read_sizes.append(size)
        if not self._data:
            return b""
        chunk, self._data = self._data[:size], self._data[size:]
        return chunk


@pytest.mark.asyncio
async def test_read_upload_limited_reads_in_bounded_chunks():
    upload = ChunkedUpload(b"123456")

    result = await read_upload_limited(upload, max_bytes=6)

    assert result == b"123456"
    assert max(upload.read_sizes) <= 7


@pytest.mark.asyncio
async def test_read_upload_limited_rejects_data_above_limit():
    upload = ChunkedUpload(b"1234567")

    with pytest.raises(UploadTooLargeError):
        await read_upload_limited(upload, max_bytes=6)
