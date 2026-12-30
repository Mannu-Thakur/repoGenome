"""Python analyzer."""
from typing import Any

from app.analysis.parser.base import TreeSitterAnalyzer
from app.analysis.parser.registry import register_analyzer
from app.analysis.symbols.models import (
    CallRelation,
    ImportRelation,
    Symbol,
    SymbolType,
)


@register_analyzer("python")
class PythonAnalyzer(TreeSitterAnalyzer):
    grammar = "python"

    def extract_symbols(
        self, tree: Any, source_code: str, file_path: str, repo_version_id: str
    ) -> list[Symbol]:
        symbols: list[Symbol] = []
        source_bytes = source_code.encode("utf8")

        def walk(node: Any, parent_name: str | None = None) -> None:
            if node.type == "class_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = source_bytes[name_node.start_byte : name_node.end_byte].decode("utf8")
                    symbols.append(
                        Symbol(
                            name=name,
                            symbol_type=SymbolType.CLASS,
                            location=self._get_location(node),
                            file_path=file_path,
                            repo_version_id=repo_version_id,
                            code_snippet=source_bytes[node.start_byte : node.end_byte].decode("utf8"),
                            parent_name=parent_name,
                        )
                    )
                    for child in node.children:
                        walk(child, name)
            elif node.type == "function_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = source_bytes[name_node.start_byte : name_node.end_byte].decode("utf8")
                    sym_type = SymbolType.METHOD if parent_name else SymbolType.FUNCTION
                    symbols.append(
                        Symbol(
                            name=name,
                            symbol_type=sym_type,
                            location=self._get_location(node),
                            file_path=file_path,
                            repo_version_id=repo_version_id,
                            code_snippet=source_bytes[node.start_byte : node.end_byte].decode("utf8"),
                            parent_name=parent_name,
                        )
                    )
            else:
                for child in node.children:
                    walk(child, parent_name)

        walk(tree.root_node)
        return symbols

    def extract_imports(self, tree: Any, source_code: str, file_path: str) -> list[ImportRelation]:
        imports: list[ImportRelation] = []
        source_bytes = source_code.encode("utf8")

        def text(node: Any) -> str:
            return source_bytes[node.start_byte : node.end_byte].decode("utf8")

        def walk(node: Any) -> None:
            if node.type in ("import_statement", "import_from_statement"):
                module_node = node.child_by_field_name("module_name")
                names: list[str] = []
                aliases: dict[str, str] = {}
                for child in node.children_by_field_name("name"):
                    name = text(child.child_by_field_name("name") or child)
                    alias_node = child.child_by_field_name("alias")
                    alias = text(alias_node) if alias_node else None
                    if module_node:
                        names.append(name)
                        if alias:
                            aliases[alias] = name
                    else:
                        imports.append(ImportRelation(
                            source_file=file_path, target_module=name, imported_symbols=[],
                            is_absolute=True, location=self._get_location(node), alias=alias,
                        ))
                if module_node:
                    module = text(module_node)
                    imports.append(ImportRelation(
                        source_file=file_path, target_module=module, imported_symbols=names,
                        is_absolute=not module.startswith("."), location=self._get_location(node),
                        aliases=aliases,
                    ))
                return
            for child in node.named_children:
                walk(child)

        walk(tree.root_node)
        return imports

    def extract_calls(self, tree: Any, source_code: str, file_path: str) -> list[CallRelation]:
        calls: list[CallRelation] = []
        source_bytes = source_code.encode("utf8")

        def walk(node: Any) -> None:
            if node.type == "call":
                func_node = node.child_by_field_name("function")
                if func_node:
                    func_name = source_bytes[func_node.start_byte : func_node.end_byte].decode("utf8")
                    calls.append(
                        CallRelation(
                            source_file=file_path,
                            caller_symbol=None,
                            callee_name=func_name,
                            location=self._get_location(node),
                        )
                    )
            for child in node.children:
                walk(child)

        walk(tree.root_node)
        return calls
