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
import time

class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, max_retries: int = 3, timeout: float = 60.0):
        if AsyncOpenAI is None:
            raise ConfigurationError("openai package is not installed")
        self._client = AsyncOpenAI(api_key=api_key, max_retries=max_retries, timeout=timeout)
        self._model = model
    
    @property
    def model_name(self) -> str: return self._model
    @property
    def provider_name(self) -> str: return 'openai'
    
    def count_tokens(self, text: str) -> int:
        try:
            import tiktoken
            enc = tiktoken.encoding_for_model(self._model)
            return len(enc.encode(text))
        except Exception:
            return len(text) // 4  # rough fallback
    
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
                raise LLMProviderError(provider='openai', detail='OpenAI returned no choices')
            usage = getattr(response, 'usage', None)
            return LLMResponse(
                content=response.choices[0].message.content or '',
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                model=response.model,
                latency_ms=latency,
                finish_reason=response.choices[0].finish_reason or 'unknown',
            )
        except LLMProviderError:
            raise
        except RateLimitError as e:
            raise LLMProviderError(provider='openai', detail='OpenAI rate limit exceeded') from e
        except APIConnectionError as e:
            raise LLMProviderError(provider='openai', detail='OpenAI connection error') from e
        except APIStatusError as e:
            raise LLMProviderError(provider='openai', detail=f'OpenAI API error {e.status_code}') from e
    
    async def structured_generate(self, messages: list[Message], schema: type, *, max_tokens: int = 4096):
        try:
            response = await self._client.beta.chat.completions.parse(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                response_format=schema,
                max_tokens=max_tokens,
            )
            if not response.choices or response.choices[0].message.parsed is None:
                raise LLMProviderError(provider='openai', detail='OpenAI returned empty structured output')
            return response.choices[0].message.parsed
        except LLMProviderError:
            raise
        except RateLimitError as e:
            raise LLMProviderError(provider='openai', detail='OpenAI rate limit exceeded') from e
        except APIConnectionError as e:
            raise LLMProviderError(provider='openai', detail='OpenAI connection error') from e
        except APIStatusError as e:
            raise LLMProviderError(provider='openai', detail=f'OpenAI API error {e.status_code}') from e
