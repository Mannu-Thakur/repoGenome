from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from openai.types.chat import ChatCompletionMessageParam


@dataclass
class Message:
    role: Literal["system", "user", "assistant"]
    content: str

def chat_messages(messages: list[Message]) -> list["ChatCompletionMessageParam"]:
    """Build the role-specific request format used by OpenAI-compatible providers."""
    result: list["ChatCompletionMessageParam"] = []
    for message in messages:
        if message.role == "system":
            result.append({"role": "system", "content": message.content})
        elif message.role == "assistant":
            result.append({"role": "assistant", "content": message.content})
        else:
            result.append({"role": "user", "content": message.content})
    return result


@dataclass
class LLMResponse:
    content: str
    prompt_tokens: int
    completion_tokens: int
    model: str
    latency_ms: float
    finish_reason: str

class LLMProvider:
    @property
    def model_name(self) -> str:
        raise NotImplementedError
    @property
    def provider_name(self) -> str:
        raise NotImplementedError
    def count_tokens(self, text: str) -> int:
        raise NotImplementedError
    async def generate(self, messages: list[Message], *, max_tokens: int = 4096, temperature: float = 0.1) -> LLMResponse:
        raise NotImplementedError
    async def structured_generate(self, messages: list[Message], schema: type, *, max_tokens: int = 4096) -> object:
        raise NotImplementedError

BaseLLMProvider = LLMProvider
