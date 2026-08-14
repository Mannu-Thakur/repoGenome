from typing import Protocol, TypeVar, runtime_checkable
from dataclasses import dataclass

@dataclass
class Message:
    role: str  # 'system' | 'user' | 'assistant'
    content: str

@dataclass
class LLMResponse:
    content: str
    prompt_tokens: int
    completion_tokens: int
    model: str
    latency_ms: float
    finish_reason: str

T = TypeVar('T')

@runtime_checkable
class LLMProvider(Protocol):
    async def generate(self, messages: list[Message], *, max_tokens: int = 4096, temperature: float = 0.1) -> LLMResponse: ...
    async def structured_generate(self, messages: list[Message], schema: type[T], *, max_tokens: int = 4096) -> T: ...
    def count_tokens(self, text: str) -> int: ...
    @property
    def model_name(self) -> str: ...
    @property
    def provider_name(self) -> str: ...
