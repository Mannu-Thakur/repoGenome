from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from anthropic.types import MessageParam
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming

try:
    from anthropic import AsyncAnthropic, RateLimitError, APIConnectionError, APIStatusError
except ImportError:  # pragma: no cover - optional SDK dependency
    AsyncAnthropic = None  # type: ignore[assignment,misc]

    class RateLimitError(Exception):  # type: ignore[no-redef]
        pass

    class APIConnectionError(Exception):  # type: ignore[no-redef]
        pass

    class APIStatusError(Exception):  # type: ignore[no-redef]
        status_code: int = 500

from app.core.exceptions import ConfigurationError, LLMProviderError
from app.infrastructure.llm.base import LLMProvider, Message, LLMResponse
import json
import time

class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, max_retries: int = 3, timeout: float = 60.0):
        if AsyncAnthropic is None:
            raise ConfigurationError("anthropic package is not installed")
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
            anthropic_msgs: list[MessageParam] = [{"role": "assistant" if m.role == "assistant" else "user", "content": m.content} for m in messages if m.role != "system"]
            system_msg = next((m.content for m in messages if m.role == "system"), "")
            
            kwargs: MessageCreateParamsNonStreaming = {
                "stream": False,
                "model": self._model,
                "messages": anthropic_msgs,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            if system_msg:
                kwargs["system"] = system_msg

            response = await self._client.messages.create(**kwargs)
            latency = (time.monotonic() - start) * 1000
            text_content = next(
                (getattr(block, "text", "") for block in (getattr(response, "content", None) or []) if getattr(block, "text", None) is not None),
                "",
            )
            usage = getattr(response, "usage", None)
            return LLMResponse(
                content=text_content,
                prompt_tokens=usage.input_tokens if usage else 0,
                completion_tokens=usage.output_tokens if usage else 0,
                model=response.model,
                latency_ms=latency,
                finish_reason=response.stop_reason or 'unknown',
            )
        except RateLimitError as e:
            raise LLMProviderError(provider='anthropic', detail='Anthropic rate limit exceeded') from e
        except APIConnectionError as e:
            raise LLMProviderError(provider='anthropic', detail='Anthropic connection error') from e
        except APIStatusError as e:
            raise LLMProviderError(provider='anthropic', detail=f'Anthropic API error {e.status_code}') from e
    
    async def structured_generate(self, messages: list[Message], schema: type, *, max_tokens: int = 4096) -> object:
        """Generate a validated Pydantic object using Anthropic tool-use with JSON fallback."""
        tool_name = f"emit_{getattr(schema, '__name__', 'structured_output').lower()}"
        input_schema = schema.model_json_schema() if hasattr(schema, "model_json_schema") else {"type": "object"}
        anthropic_msgs: list[MessageParam] = [
            {"role": "assistant" if m.role == "assistant" else "user", "content": m.content}
            for m in messages
            if m.role != "system"
        ]
        system_msg = next((m.content for m in messages if m.role == "system"), "")
        kwargs: MessageCreateParamsNonStreaming = {
            "stream": False,
            "model": self._model,
            "messages": anthropic_msgs,
            "max_tokens": max_tokens,
            "tools": [
                {
                    "name": tool_name,
                    "description": f"Return structured output conforming to {getattr(schema, '__name__', 'schema')}.",
                    "input_schema": input_schema,
                }
            ],
            "tool_choice": {"type": "tool", "name": tool_name},
        }
        if system_msg:
            kwargs["system"] = system_msg

        try:
            response = await self._client.messages.create(**kwargs)
            for block in getattr(response, "content", []) or []:
                if getattr(block, "type", None) == "tool_use" and getattr(block, "input", None) is not None:
                    payload = block.input
                    if hasattr(schema, "model_validate"):
                        return schema.model_validate(payload)
                    return payload
                if getattr(block, "type", None) == "text" and getattr(block, "text", None):
                    parsed = json.loads(block.text)
                    if hasattr(schema, "model_validate"):
                        return schema.model_validate(parsed)
                    return parsed
            raise LLMProviderError(provider="anthropic", detail="Anthropic did not return structured tool output")
        except LLMProviderError:
            raise
        except RateLimitError as e:
            raise LLMProviderError(provider='anthropic', detail='Anthropic rate limit exceeded') from e
        except APIConnectionError as e:
            raise LLMProviderError(provider='anthropic', detail='Anthropic connection error') from e
        except APIStatusError as e:
            raise LLMProviderError(provider='anthropic', detail=f'Anthropic API error {e.status_code}') from e
        except Exception as e:
            raise LLMProviderError(provider='anthropic', detail=f'Anthropic structured output validation failed: {e}') from e
