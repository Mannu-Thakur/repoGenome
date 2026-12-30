try:
    from openai import AsyncOpenAI
except ImportError:  # pragma: no cover - optional SDK dependency
    AsyncOpenAI = None  # type: ignore[assignment,misc]

from app.core.exceptions import ConfigurationError


class OpenAIEmbeddingProvider:
    def __init__(self, api_key: str, model: str = 'text-embedding-3-small', batch_size: int = 100):
        if AsyncOpenAI is None:
            raise ConfigurationError("openai package is not installed")
        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model
        self._batch_size = max(1, int(batch_size))
        self._dimension = 1536 if 'small' in model else 3072

    @property
    def dimension(self) -> int: return self._dimension
    @property
    def model_name(self) -> str: return self._model

    async def embed(self, text: str) -> list[float]:
        response = await self._client.embeddings.create(model=self._model, input=[text])
        if not response.data:
            raise RuntimeError("OpenAI embeddings returned no vectors")
        return response.data[0].embedding

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        results: list[list[float]] = []
        for i in range(0, len(texts), self._batch_size):
            batch = texts[i:i + self._batch_size]
            response = await self._client.embeddings.create(model=self._model, input=batch)
            ordered = sorted(response.data, key=lambda item: item.index)
            if [item.index for item in ordered] != list(range(len(batch))):
                raise RuntimeError("OpenAI returned incomplete or duplicate embedding indices")
            results.extend(item.embedding for item in ordered)
        return results
