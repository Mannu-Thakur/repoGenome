"""TypeScript and TSX use separate grammars but share ECMAScript extraction."""

import tree_sitter

from app.analysis.languages.javascript_analyzer import JavascriptAnalyzer
from app.analysis.parser.registry import register_analyzer


@register_analyzer("typescript")
class TypescriptAnalyzer(JavascriptAnalyzer):
    grammar = "typescript"
    entry_point = "language_typescript"

    def parse(self, source_code: str, file_path: str) -> tree_sitter.Tree | None:
        if self.parser is None:
            return None
        if file_path.lower().endswith(".tsx"):
            import tree_sitter_typescript

            language = tree_sitter.Language(tree_sitter_typescript.language_tsx())
            return tree_sitter.Parser(language).parse(source_code.encode("utf8"))
        return super().parse(source_code, file_path)
