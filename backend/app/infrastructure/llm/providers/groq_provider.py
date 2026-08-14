from openai import AsyncOpenAI
from openai import RateLimitError, APIConnectionError, APIStatusError
from app.core.exceptions import LLMProviderError
from app.infrastructure.llm.base import LLMProvider, Message, LLMResponse
import time

class GroqProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, max_retries: int = 3, timeout: float = 60.0):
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
            return LLMResponse(
                content=response.choices[0].message.content or '',
                prompt_tokens=response.usage.prompt_tokens if response.usage else 0,
                completion_tokens=response.usage.completion_tokens if response.usage else 0,
                model=response.model,
                latency_ms=latency,
                finish_reason=response.choices[0].finish_reason or 'unknown',
            )
        except RateLimitError as e:
            raise LLMProviderError(f'Groq rate limit exceeded', provider='groq') from e
        except APIConnectionError as e:
            raise LLMProviderError(f'Groq connection error', provider='groq') from e
        except APIStatusError as e:
            raise LLMProviderError(f'Groq API error {e.status_code}', provider='groq') from e
    
    async def structured_generate(self, messages: list[Message], schema: type, *, max_tokens: int = 4096):
        try:
            # Groq does not natively support the exact beta parse like OpenAI, we fallback to tool calling if needed.
            # But we can try the same API if their OpenAI compatible endpoint supports it.
            # If not, raise NotImplementedError
            raise NotImplementedError("Structured generate via Pydantic schema may not be fully supported on Groq yet")
        except RateLimitError as e:
            raise LLMProviderError(f'Groq rate limit exceeded', provider='groq') from e
        except APIConnectionError as e:
            raise LLMProviderError(f'Groq connection error', provider='groq') from e
        except APIStatusError as e:
            raise LLMProviderError(f'Groq API error {e.status_code}', provider='groq') from e
