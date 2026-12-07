from app.domain.ai_analysis.ports import EmbeddingPort


class FakeEmbeddingPort(EmbeddingPort):

    def __init__(self) -> None:
        self.calls = 0

    async def generate_embedding(self, text: str) -> list[float]:
        self.calls += 1
        return [0.1] * 768
