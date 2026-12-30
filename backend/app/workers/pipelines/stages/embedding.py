from typing import Any
import math
from types import SimpleNamespace
from typing import Protocol
import uuid
import structlog
from sqlalchemy import text
from app.core.config import settings
from app.infrastructure.embeddings.chunker import SemanticChunker
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

logger = structlog.get_logger(__name__)


class EmbeddingProvider(Protocol):
    async def embed(self, text: str) -> list[float]: ...

    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...


def _get_embedding_provider() -> EmbeddingProvider | None:
    provider_name = (settings.embedding.provider or "openai").lower()
    if provider_name == "openai" and settings.embedding.api_key:
        from app.infrastructure.embeddings.providers.openai_embeddings import OpenAIEmbeddingProvider
        return OpenAIEmbeddingProvider(
            api_key=settings.embedding.api_key,
            model=settings.embedding.model,
            batch_size=settings.embedding.batch_size,
        )
    if provider_name == "huggingface":
        from app.infrastructure.embeddings.providers.huggingface_embeddings import HuggingFaceEmbeddingProvider
        return HuggingFaceEmbeddingProvider(model_name=settings.embedding.model)
    return None


class EmbeddingStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        symbols: list[dict[str, Any]] = context.data.get("symbols") or []
        session = context.data.get("db_session")
        version_id = context.repository_version_id
        provider = context.data.get("embedding_provider")

        syms_by_file: dict[str, list[SimpleNamespace]] = {}
        for s in symbols:
            syms_by_file.setdefault(s["file_path"], []).append(
                SimpleNamespace(
                    id=str(s["id"]),
                    symbol_type=s["symbol_type"],
                    start_line=s["start_line"],
                    end_line=s["end_line"],
                    language=s["language"],
                    qualified_name=s["qualified_name"],
                )
            )

        chunker = SemanticChunker()
        chunks: list[dict[str, Any]] = []
        for rel_path, source_code in file_sources.items():
            file_syms = syms_by_file.get(rel_path)
            if not file_syms:
                continue
            parsed_ns = SimpleNamespace(file_path=rel_path, symbols=file_syms)
            chunks.extend(chunker.chunk_file(parsed_ns, source_code))

        # Optionally generate real vector embeddings if a provider is passed or configured
        vectors: list[list[float]] = []
        if chunks:
            if provider is None:
                try:
                    provider = _get_embedding_provider()
                except Exception as err:
                    logger.warning("Embedding provider unavailable; storing references only", error=str(err))
            if provider is not None:
                try:
                    batch = await provider.embed_batch([c["content"] for c in chunks])
                    if len(batch) != len(chunks):
                        raise ValueError("Embedding vector count does not match chunk count")
                    vectors = batch
                except Exception as err:
                    logger.warning("Batch embedding generation failed", error=str(err))

        # Persist EmbeddingReference rows (and pgvector document_chunks when running on PostgreSQL)
        refs_created = 0
        if session is not None and version_id:
            from app.domain.models import EmbeddingReference

            version_uuid = uuid.UUID(str(version_id)) if not isinstance(version_id, uuid.UUID) else version_id
            items_to_ref = chunks if chunks else [
                {"source_type": s["symbol_type"].value if hasattr(s["symbol_type"], "value") else str(s["symbol_type"]),
                 "source_id": str(s["id"]),
                 "content": "",
                 "metadata": {"file_path": s.get("file_path", "")}}
                for s in symbols
            ]
            for item in items_to_ref:
                session.add(
                    EmbeddingReference(
                        id=uuid.uuid4(),
                        repository_version_id=version_uuid,
                        reference_type=str(item["source_type"]),
                        reference_id=str(item["source_id"]),
                    )
                )
                refs_created += 1

            # Write vectors into document_chunks only on PostgreSQL with pgvector
            dialect_name = ""
            try:
                bind = session.get_bind()
                dialect_name = bind.dialect.name if bind is not None else ""
            except Exception:
                dialect_name = ""

            if vectors and dialect_name == "postgresql":
                for chunk, vec in zip(chunks, vectors, strict=True):
                    clean_vec = [float(x) for x in vec]
                    if not all(math.isfinite(x) for x in clean_vec):
                        logger.warning(
                            "Skipping document_chunk with non-finite embedding value",
                            file_path=chunk["metadata"].get("file_path", ""),
                        )
                        continue
                    await session.execute(
                        text(
                            """
                            INSERT INTO document_chunks (id, repository_version_id, file_path, content, embedding)
                            VALUES (:id, :version_id, :file_path, :content, CAST(:embedding AS vector))
                            """
                        ),
                        {
                            "id": uuid.uuid4(),
                            "version_id": version_uuid,
                            "file_path": chunk["metadata"].get("file_path", ""),
                            "content": chunk["content"],
                            "embedding": "[" + ",".join(str(x) for x in clean_vec) + "]",
                        },
                    )
            await session.flush()

        context.data["chunks"] = chunks
        context.data["vectors_generated"] = len(vectors)
        context.data["embedding_refs_created"] = refs_created
        context.data["embeddings"] = bool(chunks or refs_created)
        return StageResult(
            success=True,
            message=f"Prepared {len(chunks)} chunks, {refs_created} refs, {len(vectors)} vectors",
        )
