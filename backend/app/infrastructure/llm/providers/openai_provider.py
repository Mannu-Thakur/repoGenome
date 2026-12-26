from openai import AsyncOpenAI
from openai import RateLimitError, APIConnectionError, APIStatusError
from app.core.exceptions import LLMProviderError
from app.infrastructure.llm.base import LLMProvider, Message, LLMResponse
import time

class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, max_retries: int = 3, timeout: float = 60.0):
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
            return LLMResponse(
                content=response.choices[0].message.content or '',
                prompt_tokens=response.usage.prompt_tokens,
                completion_tokens=response.usage.completion_tokens,
                model=response.model,
                latency_ms=latency,
                finish_reason=response.choices[0].finish_reason or 'unknown',
            )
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
            return response.choices[0].message.parsed
        except RateLimitError as e:
            raise LLMProviderError(provider='openai', detail='OpenAI rate limit exceeded') from e
        except APIConnectionError as e:
            raise LLMProviderError(provider='openai', detail='OpenAI connection error') from e
        except APIStatusError as e:
            raise LLMProviderError(provider='openai', detail=f'OpenAI API error {e.status_code}') from e
