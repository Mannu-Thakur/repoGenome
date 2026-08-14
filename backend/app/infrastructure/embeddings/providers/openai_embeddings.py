from openai import AsyncOpenAI

class OpenAIEmbeddingProvider:
    def __init__(self, api_key: str, model: str = 'text-embedding-3-small', batch_size: int = 100):
        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model
        self._batch_size = batch_size
        self._dimension = 1536 if 'small' in model else 3072
    
    @property
    def dimension(self) -> int: return self._dimension
    @property
    def model_name(self) -> str: return self._model
    
    async def embed(self, text: str) -> list[float]:
        response = await self._client.embeddings.create(model=self._model, input=[text])
        return response.data[0].embedding
    
    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        results = []
        for i in range(0, len(texts), self._batch_size):
            batch = texts[i:i + self._batch_size]
            response = await self._client.embeddings.create(model=self._model, input=batch)
            results.extend([d.embedding for d in sorted(response.data, key=lambda x: x.index)])
        return results
