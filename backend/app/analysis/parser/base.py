"""Base protocols for Language Analyzers."""
from importlib import import_module
from typing import Any, Protocol

import tree_sitter

from app.analysis.symbols.models import CallRelation, ImportRelation, Location, Symbol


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


class TreeSitterAnalyzer:
    """Set up the optional grammar and share source positions across languages."""

    grammar: str
    entry_point = "language"

    def __init__(self) -> None:
        self.lang: tree_sitter.Language | None = None
        self.parser: tree_sitter.Parser | None = None
        try:
            grammar = import_module(f"tree_sitter_{self.grammar}")
        except ImportError:
            return
        self.lang = tree_sitter.Language(getattr(grammar, self.entry_point)())
        self.parser = tree_sitter.Parser(self.lang)

    def parse(self, source_code: str, file_path: str) -> tree_sitter.Tree | None:
        if self.parser is None:
            return None
        return self.parser.parse(source_code.encode("utf8"))

    @staticmethod
    def _get_location(node: tree_sitter.Node) -> Location:
        return Location(
            start_point=node.start_point,
            end_point=node.end_point,
            start_byte=node.start_byte,
            end_byte=node.end_byte,
        )
