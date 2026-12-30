import structlog
import uuid
from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import false, or_, select
import re
from time import perf_counter
from app.infrastructure.postgres.session import get_db
from fastapi import Depends
from app.ai.planner.intent_classifier import IntentClassifier
from app.ai.planner.query_planner import QueryPlanner
from app.ai.retrieval.graph_retriever import GraphRetriever
from app.ai.retrieval.code_retriever import CodeRetriever
from app.ai.retrieval.git_retriever import GitRetriever
from app.ai.retrieval.vector_retriever import VectorRetriever
from app.ai.retrieval.context_builder import ContextBuilder
from app.ai.reasoning.engine import AIReasoningEngine
from app.ai.validation.claim_validator import ClaimValidator
from app.ai.validation.confidence_calibrator import ConfidenceCalibrator
from app.ai.citations.builder import CitationBuilder
from pydantic import BaseModel, ConfigDict

logger = structlog.get_logger(__name__)

class FinalResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    answer: str
    confidence: float
    citations: list[dict[str, Any]]
    metadata: Dict[str, Any]

class AIService:
    def __init__(
        self, 
        session: Optional[AsyncSession] = None,
        intent_classifier: Optional[IntentClassifier] = None,
        query_planner: Optional[QueryPlanner] = None,
        graph_retriever: Optional[GraphRetriever] = None,
        code_retriever: Optional[CodeRetriever] = None,
        git_retriever: Optional[GitRetriever] = None,
        vector_retriever: Optional[VectorRetriever] = None,
        context_builder: Optional[ContextBuilder] = None,
        reasoning_engine: Optional[AIReasoningEngine] = None,
        claim_validator: Optional[ClaimValidator] = None,
        confidence_calibrator: Optional[ConfidenceCalibrator] = None,
        citation_builder: Optional[CitationBuilder] = None
    ) -> None:
        self.session = session
        self.intent_classifier = intent_classifier or IntentClassifier()
        self.query_planner = query_planner or QueryPlanner()
        self.graph_retriever = graph_retriever
        self.code_retriever = code_retriever or CodeRetriever(session=session)
        self.git_retriever = git_retriever or GitRetriever()
        self.vector_retriever = vector_retriever or (VectorRetriever(session=session) if session is not None else None)
        self.context_builder = context_builder or ContextBuilder()
        if reasoning_engine is not None:
            self.reasoning_engine = reasoning_engine
        else:
            llm_provider = None
            try:
                from app.core.config import settings
                if settings.llm.api_key:
                    from app.infrastructure.llm.factory import get_llm_provider
                    llm_provider = get_llm_provider()
            except Exception as err:
                logger.debug("LLM provider unavailable; using AST fallback", error=str(err))
            self.reasoning_engine = AIReasoningEngine(llm_provider=llm_provider)
        self.claim_validator = claim_validator
        self.confidence_calibrator = confidence_calibrator or ConfidenceCalibrator()
        self.citation_builder = citation_builder or CitationBuilder()

    async def _resolve_version_id(self, repository_id: uuid.UUID) -> Optional[uuid.UUID]:
        if not self.session:
            return None
        from sqlalchemy import select
        from app.domain.models import Repository, RepositoryVersion

        version_stmt = (
            select(RepositoryVersion.id)
            .join(Repository, RepositoryVersion.repository_id == Repository.id)
            .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
            .order_by(RepositoryVersion.created_at.desc())
        )
        return (await self.session.execute(version_stmt)).scalars().first()

    async def process_query(
        self,
        query: str,
        repository_id: uuid.UUID,
        user_id: Optional[uuid.UUID] = None,
    ) -> FinalResponse:
        logger.bind(repository_id=str(repository_id), query=query)
        logger.info("Processing user query")

        if self.session is not None and user_id is not None:
            try:
                from app.domain.models import QueryRecord

                self.session.add(QueryRecord(id=uuid.uuid4(), user_id=user_id, query_text=query))
                await self.session.flush()
            except Exception as q_err:
                logger.debug("Skipping QueryRecord persistence", error=str(q_err))

        version_id = await self._resolve_version_id(repository_id)
        if version_id is None:
            return self._no_index()

        try:
            intent = await self.intent_classifier.classify(query)
            plan = await self.query_planner.create_plan(intent)

            graph_data = (
                await self.graph_retriever.retrieve_paths(
                    intent.symbols,
                    plan.graph_params,
                    repository_version_id=str(version_id) if version_id else None,
                )
                if (self.graph_retriever and plan.graph_params)
                else []
            )
            code_data = await self.code_retriever.retrieve_code(
                intent.symbols,
                intent.files,
                repository_version_id=version_id,
            )
            git_data = (
                await self.git_retriever.retrieve_history(intent.files)
                if (self.git_retriever and plan.require_git_history)
                else []
            )
            vector_data = []
            if self.vector_retriever and plan.top_k_vectors > 0:
                try:
                    from app.core.config import settings
                    if settings.embedding.api_key or settings.embedding.provider.lower() == "huggingface":
                        from app.workers.pipelines.stages.embedding import _get_embedding_provider
                        emb_provider = _get_embedding_provider()
                        if emb_provider is not None:
                            query_vec = await emb_provider.embed(query)
                            vector_data = await self.vector_retriever.retrieve_similar_chunks(
                                query_vec,
                                plan.top_k_vectors,
                                repository_version_id=version_id,
                            )
                except Exception as vec_err:
                    logger.debug("Skipping vector retrieval", error=str(vec_err))

            context = await self.context_builder.build(graph_data, code_data, git_data, vector_data)
            reasoning_result = await self.reasoning_engine.reason(query, context, intent.query_type)

            if reasoning_result.answer and not reasoning_result.answer.startswith("Analyzed architecture for query:"):
                validator = self.claim_validator or (
                    ClaimValidator(session=self.session, repository_version_id=version_id)
                    if self.session is not None
                    else None
                )
                if validator:
                    is_valid, unverified = await validator.validate(reasoning_result.answer)
                else:
                    is_valid, unverified = True, []

                confidence = self.confidence_calibrator.calibrate(is_valid, unverified)
                citations = self.citation_builder.build_citations(
                    reasoning_result.answer,
                    code_snippets=code_data,
                )
                return FinalResponse(
                    answer=reasoning_result.answer,
                    confidence=confidence,
                    citations=[c.model_dump() for c in citations],
                    metadata={
                        "latency_ms": reasoning_result.latency_ms,
                        "tokens": reasoning_result.prompt_tokens + reasoning_result.completion_tokens,
                        "plan_id": str(plan.plan_id),
                        "repository_version_id": str(version_id) if version_id else None,
                        "unverified_claims": unverified,
                    },
                )
        except Exception as err:
            logger.warning("AI reasoning fallback to database AST lookup", error=str(err))

        # Perform intelligent AST Graph & Database reasoning over indexed repository telemetry
        return await self._generate_smart_ast_response(query, repository_id, version_id=version_id)

    async def _generate_smart_ast_response(
        self,
        query: str,
        repository_id: uuid.UUID,
        version_id: Optional[uuid.UUID] = None,
    ) -> FinalResponse:
        from app.domain.models import ApiEndpoint, FileRecord, RiskFinding, Symbol

        if self.session is None:
            return self._no_index()
        start = perf_counter()
        version_id = version_id or await self._resolve_version_id(repository_id)
        if version_id is None:
            return self._no_index()

        words = re.findall(r"[a-z0-9_]+", query.lower())
        citations: list[dict[str, Any]] = []
        lines: list[str] = []
        try:
            if any(w.startswith(("risk", "hotspot", "vulnerab", "bug", "issue")) for w in words):
                stmt = (
                    select(RiskFinding)
                    .where(RiskFinding.repository_version_id == version_id)
                    .order_by(RiskFinding.score.desc(), RiskFinding.id)
                    .limit(5)
                )
                for risk in await self.session.scalars(stmt):
                    detail = risk.description or risk.explanation
                    lines.append(f"- {risk.severity.value.upper()} | {risk.target_name} | {detail}")
                    citations.append({
                        "id": str(risk.id), "sourcePath": risk.target_id,
                        "content": detail,
                    })
                heading = "Top indexed risk findings"
            else:
                matches = (
                    select(Symbol, FileRecord)
                    .join(FileRecord, Symbol.file_id == FileRecord.id)
                    .where(Symbol.repository_version_id == version_id,
                           FileRecord.repository_version_id == version_id)
                )
                if any(w in {"api", "apis", "endpoint", "endpoints", "routes"} for w in words):
                    matches = matches.where(Symbol.id.in_(
                        select(ApiEndpoint.handler_symbol_id)
                        .where(ApiEndpoint.repository_version_id == version_id)
                    ))
                    heading = "Indexed API handlers"
                else:
                    ignored = {"show", "what", "where", "which", "does", "this", "that", "with",
                               "from", "about", "repository", "codebase", "explain", "list", "the"}
                    terms = [w for w in words if len(w) > 2 and w not in ignored][:6]
                    if any(w.startswith(("auth", "login", "security")) for w in words):
                        terms.extend(["auth", "login", "token", "user"])
                    if any(w in {"db", "schema", "database", "models", "tables"} for w in words):
                        terms.extend(["model", "schema", "database"])
                    if terms:
                        matches = matches.where(or_(*(
                            field.icontains(term, autoescape=True)
                            for term in set(terms) for field in (Symbol.name, FileRecord.path)
                        )))
                    else:
                        matches = matches.where(false())
                    heading = "Matching indexed symbols"
                ordered = matches.order_by(FileRecord.path, Symbol.start_line, Symbol.id).limit(6)
                for symbol, file in await self.session.execute(ordered):
                    lines.append(
                        f"- {symbol.qualified_name} in {file.path} "
                        f"(lines {symbol.start_line}-{symbol.end_line})"
                    )
                    citations.append({
                        "id": str(symbol.id), "sourcePath": file.path,
                        "lineNumber": symbol.start_line,
                        "content": symbol.signature or symbol.qualified_name,
                    })
            answer = heading + "\n" + ("\n".join(lines) if lines else "No matches in this snapshot.")
        except Exception as exc:
            logger.warning("Indexed lookup failed", error=str(exc))
            answer = "Could not read this repository's index. Please retry."
            citations = []

        return FinalResponse(
            answer=answer,
            confidence=0.95 if citations else 0.0,
            citations=citations,
            metadata={
                "ast_reasoning": True,
                "repository_version_id": str(version_id),
                "latency_ms": round((perf_counter() - start) * 1000),
            },
        )

    @staticmethod
    def _no_index() -> FinalResponse:
        return FinalResponse(
            answer="No published index is available for this repository. Check its indexing history.",
            confidence=0.0,
            citations=[],
            metadata={"repository_version_id": None},
        )


def get_ai_service(db: AsyncSession = Depends(get_db)) -> AIService:
    return AIService(session=db)

