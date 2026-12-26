import json
import time
try:
    from openai import AsyncOpenAI, RateLimitError, APIConnectionError, APIStatusError
except ImportError:  # pragma: no cover - optional SDK dependency
    AsyncOpenAI = None  # type: ignore[assignment,misc]

    class RateLimitError(Exception):  # type: ignore[no-redef]
        pass

    class APIConnectionError(Exception):  # type: ignore[no-redef]
        pass

    class APIStatusError(Exception):  # type: ignore[no-redef]
        status_code: int = 500

from app.core.exceptions import ConfigurationError, LLMProviderError
from app.infrastructure.llm.base import LLMProvider, Message, LLMResponse

class GroqProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, max_retries: int = 3, timeout: float = 60.0):
        if AsyncOpenAI is None:
            raise ConfigurationError("openai package is not installed (required for GroqProvider)")
        self._client = AsyncOpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1", max_retries=max_retries, timeout=timeout)
        self._model = model
    
    @property
    def model_name(self) -> str: return self._model
    @property
    def provider_name(self) -> str: return 'groq'
    
    def count_tokens(self, text: str) -> int:
        return len(text) // 4
    
    async def generate(self, messages: list[Message], *, max_tokens: int = 4096, temperature: float = 0.1) -> LLMResponse:
        start = time.monotonic()
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                max_tokens=max_tokens,
                temperature=temperature,
            )
            latency = (time.monotonic() - start) * 1000
            if not response.choices:
                raise LLMProviderError(provider='groq', detail='Groq returned no choices')
            return LLMResponse(
                content=response.choices[0].message.content or '',
                prompt_tokens=response.usage.prompt_tokens if response.usage else 0,
                completion_tokens=response.usage.completion_tokens if response.usage else 0,
                model=response.model,
                latency_ms=latency,
                finish_reason=response.choices[0].finish_reason or 'unknown',
            )
        except LLMProviderError:
            raise
        except RateLimitError as e:
            raise LLMProviderError(provider='groq', detail='Groq rate limit exceeded') from e
        except APIConnectionError as e:
            raise LLMProviderError(provider='groq', detail='Groq connection error') from e
        except APIStatusError as e:
            raise LLMProviderError(provider='groq', detail=f'Groq API error {e.status_code}') from e
    
    async def structured_generate(self, messages: list[Message], schema: type, *, max_tokens: int = 4096):
        """Generate a validated Pydantic object via Groq JSON object mode."""
        schema_json = json.dumps(schema.model_json_schema()) if hasattr(schema, "model_json_schema") else "{}"
        schema_instruction = (
            "Respond with ONLY a valid JSON object matching this JSON Schema (no markdown fences, no commentary):\n"
            f"{schema_json}"
        )
        payload_messages = [{"role": "system", "content": schema_instruction}] + [
            {"role": m.role, "content": m.content} for m in messages
        ]
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=payload_messages,
                response_format={"type": "json_object"},
                max_tokens=max_tokens,
                temperature=0.0,
            )
            if not response.choices:
                raise LLMProviderError(provider="groq", detail="Groq returned no choices")
            raw_content = (response.choices[0].message.content or "").strip()
            if not raw_content:
                raise LLMProviderError(provider="groq", detail="Groq returned empty structured output")
            if hasattr(schema, "model_validate_json"):
                return schema.model_validate_json(raw_content)
            return json.loads(raw_content)
        except LLMProviderError:
            raise
        except RateLimitError as e:
            raise LLMProviderError(provider='groq', detail='Groq rate limit exceeded') from e
        except APIConnectionError as e:
            raise LLMProviderError(provider='groq', detail='Groq connection error') from e
        except APIStatusError as e:
            raise LLMProviderError(provider='groq', detail=f'Groq API error {e.status_code}') from e
        except Exception as e:
            raise LLMProviderError(provider='groq', detail=f'Groq structured output validation failed: {e}') from e
