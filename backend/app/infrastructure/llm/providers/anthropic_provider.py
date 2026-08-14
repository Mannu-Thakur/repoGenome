from anthropic import AsyncAnthropic, RateLimitError, APIConnectionError, APIStatusError
from app.core.exceptions import LLMProviderError
from app.infrastructure.llm.base import LLMProvider, Message, LLMResponse
import time

class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, max_retries: int = 3, timeout: float = 60.0):
        self._client = AsyncAnthropic(api_key=api_key, max_retries=max_retries, timeout=timeout)
        self._model = model
    
    @property
    def model_name(self) -> str: return self._model
    @property
    def provider_name(self) -> str: return 'anthropic'
    
    def count_tokens(self, text: str) -> int:
        return len(text) // 4  # rough fallback, Anthropic provides exact count in response
    
    async def generate(self, messages: list[Message], *, max_tokens: int = 4096, temperature: float = 0.1) -> LLMResponse:
        start = time.monotonic()
        try:
            anthropic_msgs = [{"role": "assistant" if m.role == "assistant" else "user", "content": m.content} for m in messages if m.role != "system"]
            system_msg = next((m.content for m in messages if m.role == "system"), "")
            
            kwargs = {
                "model": self._model,
                "messages": anthropic_msgs,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            if system_msg:
                kwargs["system"] = system_msg

            response = await self._client.messages.create(**kwargs)
            latency = (time.monotonic() - start) * 1000
            
            return LLMResponse(
                content=response.content[0].text,
                prompt_tokens=response.usage.input_tokens,
                completion_tokens=response.usage.output_tokens,
                model=response.model,
                latency_ms=latency,
                finish_reason=response.stop_reason or 'unknown',
            )
        except RateLimitError as e:
            raise LLMProviderError(f'Anthropic rate limit exceeded', provider='anthropic') from e
        except APIConnectionError as e:
            raise LLMProviderError(f'Anthropic connection error', provider='anthropic') from e
        except APIStatusError as e:
            raise LLMProviderError(f'Anthropic API error {e.status_code}', provider='anthropic') from e
    
    async def structured_generate(self, messages: list[Message], schema: type, *, max_tokens: int = 4096):
        raise NotImplementedError("Structured generate not natively supported for Anthropic in this wrapper yet")
