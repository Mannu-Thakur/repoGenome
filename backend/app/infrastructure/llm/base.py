from dataclasses import dataclass

@dataclass
class Message:
    role: str
    content: str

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
    async def structured_generate(self, messages: list[Message], schema: type, *, max_tokens: int = 4096):
        raise NotImplementedError

BaseLLMProvider = LLMProvider
