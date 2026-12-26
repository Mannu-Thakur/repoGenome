import asyncio
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.ai.retrieval.code_retriever import CodeRetriever
from app.core.exceptions import LLMProviderError
from app.domain.enums import LanguageCode, SymbolType
from app.domain.models import FileRecord, Repository, RepositoryVersion, Symbol
from app.infrastructure.llm.base import Message
from app.infrastructure.llm.providers.anthropic_provider import AnthropicProvider
from app.infrastructure.llm.providers.groq_provider import GroqProvider
from app.infrastructure.llm.providers.openai_provider import OpenAIProvider
from app.infrastructure.postgres.base import Base


def test_openai_provider_handles_missing_usage_and_empty_choices():
    prov = OpenAIProvider.__new__(OpenAIProvider)
    prov._model = "gpt-4o"
    prov._client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=AsyncMock(
                    return_value=SimpleNamespace(
                        choices=[SimpleNamespace(message=SimpleNamespace(content="ok"), finish_reason="stop")],
                        usage=None,
                        model="gpt-4o",
                    )
                )
            )
        )
    )
    res = asyncio.run(prov.generate([Message(role="user", content="hi")]))
    assert res.content == "ok"
    assert res.prompt_tokens == 0
    assert res.completion_tokens == 0

    prov._client.chat.completions.create = AsyncMock(
        return_value=SimpleNamespace(choices=[], usage=None, model="gpt-4o")
    )
    with pytest.raises(LLMProviderError, match="no choices"):
        asyncio.run(prov.generate([Message(role="user", content="hi")]))


def test_anthropic_provider_handles_empty_or_non_text_blocks():
    prov = AnthropicProvider.__new__(AnthropicProvider)
    prov._model = "claude-3-5-sonnet"
    prov._client = SimpleNamespace(
        messages=SimpleNamespace(
            create=AsyncMock(
                return_value=SimpleNamespace(
                    content=[SimpleNamespace(type="tool_use"), SimpleNamespace(type="text", text="hello")],
                    usage=None,
                    model="claude-3-5-sonnet",
                    stop_reason="end_turn",
                )
            )
        )
    )
    res = asyncio.run(prov.generate([Message(role="user", content="hi")]))
    assert res.content == "hello"
    assert res.prompt_tokens == 0

    prov._client.messages.create = AsyncMock(
        return_value=SimpleNamespace(content=[], usage=None, model="claude-3-5-sonnet", stop_reason="end_turn")
    )
    empty_res = asyncio.run(prov.generate([Message(role="user", content="hi")]))
    assert empty_res.content == ""


def test_groq_provider_handles_empty_choices():
    prov = GroqProvider.__new__(GroqProvider)
    prov._model = "llama-3.3-70b"
    prov._client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=AsyncMock(return_value=SimpleNamespace(choices=[], usage=None, model="llama-3.3-70b"))
            )
        )
    )
    with pytest.raises(LLMProviderError, match="no choices"):
        asyncio.run(prov.generate([Message(role="user", content="hi")]))


def test_code_retriever_escapes_like_wildcards(tmp_path: Path):
    db_file = tmp_path / "phase16_code.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    repo_id, ver_id = uuid.uuid4(), uuid.uuid4()
    f_under, f_other = uuid.uuid4(), uuid.uuid4()

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                Repository(id=repo_id, name="cr-repo"),
                RepositoryVersion(id=ver_id, repository_id=repo_id, commit_sha="cr1"),
                FileRecord(id=f_under, repository_version_id=ver_id, path="app/a_b.py", language=LanguageCode.PYTHON, lines=5, content_hash="h", size_bytes=50),
                FileRecord(id=f_other, repository_version_id=ver_id, path="app/axb.py", language=LanguageCode.PYTHON, lines=5, content_hash="h", size_bytes=50),
                Symbol(id=uuid.uuid4(), repository_version_id=ver_id, file_id=f_under, name="fn_under", qualified_name="fn_under", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=1, end_line=2, start_column=0, end_column=1, complexity=1, content_hash="h"),
                Symbol(id=uuid.uuid4(), repository_version_id=ver_id, file_id=f_other, name="fn_other", qualified_name="fn_other", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=1, end_line=2, start_column=0, end_column=1, complexity=1, content_hash="h"),
            ])
            await session.commit()

            rows = await CodeRetriever(session).retrieve_code([], ["a_b.py"], repository_version_id=ver_id)
            assert [r["file_path"] for r in rows] == ["app/a_b.py"]
        await engine.dispose()

    asyncio.run(_run())
