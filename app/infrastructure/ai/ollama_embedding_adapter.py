import httpx

from app.domain.common.exceptions import ServiceUnavailableError


class OllamaEmbeddingAdapter:
    """Implements EmbeddingPort against the Ollama local inference API."""

    def __init__(self, base_url: str, model: str, timeout: float = 120.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout

    async def generate_embedding(self, text: str) -> list[float]:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._base_url}/api/embeddings",
                    json={"model": self._model, "prompt": text},
                )
        except httpx.RequestError as exc:
            raise ServiceUnavailableError(
                code="embedding_provider_unavailable",
                details="The embedding provider is temporarily unavailable.",
            ) from exc

        if response.status_code != 200:
            raise RuntimeError(f"Ollama API error {response.status_code}: {response.text}")

        data: dict = response.json()
        return data["embedding"]
