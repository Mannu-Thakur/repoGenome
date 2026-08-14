from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.llm.providers.openai_provider import OpenAIProvider
from app.infrastructure.llm.providers.anthropic_provider import AnthropicProvider
from app.infrastructure.llm.providers.groq_provider import GroqProvider

def get_llm_provider() -> LLMProvider:
    provider = settings.llm.provider.lower()
    
    if provider == "openai":
        if not settings.llm.openai_api_key:
            raise ConfigurationError("OpenAI API key not configured")
        return OpenAIProvider(
            api_key=settings.llm.openai_api_key,
            model=settings.llm.model
        )
    elif provider == "anthropic":
        if not settings.llm.anthropic_api_key:
            raise ConfigurationError("Anthropic API key not configured")
        return AnthropicProvider(
            api_key=settings.llm.anthropic_api_key,
            model=settings.llm.model
        )
    elif provider == "groq":
        if not settings.llm.groq_api_key:
            raise ConfigurationError("Groq API key not configured")
        return GroqProvider(
            api_key=settings.llm.groq_api_key,
            model=settings.llm.model
        )
    else:
        raise ConfigurationError(f"Unknown LLM provider: {provider}")
