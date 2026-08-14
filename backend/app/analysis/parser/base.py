"""Base protocols for Language Analyzers."""
from typing import Any, Protocol

from app.analysis.symbols.models import CallRelation, ImportRelation, Symbol


class LanguageAnalyzer(Protocol):
    def parse(self, source_code: str, file_path: str) -> Any:
        """Parse source code into an AST."""
        ...

    def extract_symbols(
        self, tree: Any, source_code: str, file_path: str, repo_version_id: str
    ) -> list[Symbol]:
        """Extract definitional symbols from the AST."""
        ...

    def extract_imports(
        self, tree: Any, source_code: str, file_path: str
    ) -> list[ImportRelation]:
        """Extract import relationships from the AST."""
        ...

    def extract_calls(
        self, tree: Any, source_code: str, file_path: str
    ) -> list[CallRelation]:
        """Extract function/method call relations from the AST."""
        ...
