"""Language Analyzer Registry."""
from typing import Callable, Type

from app.analysis.parser.base import LanguageAnalyzer

_ANALYZER_REGISTRY: dict[str, Type[LanguageAnalyzer]] = {}


def register_analyzer(language: str) -> Callable[[Type[LanguageAnalyzer]], Type[LanguageAnalyzer]]:
    def decorator(cls: Type[LanguageAnalyzer]) -> Type[LanguageAnalyzer]:
        _ANALYZER_REGISTRY[language.lower()] = cls
        return cls
    return decorator


def get_analyzer(language: str) -> LanguageAnalyzer:
    analyzer_cls = _ANALYZER_REGISTRY.get(language.lower())
    if not analyzer_cls:
        raise ValueError(f"No analyzer registered for language: {language}")
    return analyzer_cls()
