from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.infrastructure.llm.base import LLMProvider


def get_llm_provider() -> LLMProvider:
    provider = settings.llm.provider.lower()
    api_key = settings.llm.api_key

    if provider == "openai":
        if not api_key:
            raise ConfigurationError("OpenAI API key not configured (set LLM_API_KEY)")
        from app.infrastructure.llm.providers.openai_provider import OpenAIProvider
        return OpenAIProvider(api_key=api_key, model=settings.llm.model)
    elif provider == "anthropic":
        if not api_key:
            raise ConfigurationError("Anthropic API key not configured (set LLM_API_KEY)")
        from app.infrastructure.llm.providers.anthropic_provider import AnthropicProvider
        return AnthropicProvider(api_key=api_key, model=settings.llm.model)
    elif provider == "groq":
        if not api_key:
            raise ConfigurationError("Groq API key not configured (set LLM_API_KEY)")
        from app.infrastructure.llm.providers.groq_provider import GroqProvider
        return GroqProvider(api_key=api_key, model=settings.llm.model)
    else:
        raise ConfigurationError(f"Unknown LLM provider: {provider}")
