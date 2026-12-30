import asyncio


class HuggingFaceEmbeddingProvider:
    def __init__(self, model_name: str = 'sentence-transformers/all-MiniLM-L6-v2', batch_size: int = 32):
        from sentence_transformers import SentenceTransformer
        self._model = SentenceTransformer(model_name)
        self._dimension = int(self._model.get_sentence_embedding_dimension())
        self._model_name = model_name
        self._batch_size = max(1, int(batch_size))

    @property
    def dimension(self) -> int: return self._dimension
    @property
    def model_name(self) -> str: return self._model_name

    async def embed(self, text: str) -> list[float]:
        embeddings = await asyncio.to_thread(self._model.encode, [text])
        return [float(value) for value in embeddings[0].tolist()]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        results = []
        for i in range(0, len(texts), self._batch_size):
            batch = texts[i:i + self._batch_size]
            embeddings = await asyncio.to_thread(self._model.encode, batch)
            results.extend([e.tolist() for e in embeddings])
        return results
