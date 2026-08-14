"""C++ analyzer."""
from typing import Any
import tree_sitter
try:
    import tree_sitter_cpp
except ImportError:
    tree_sitter_cpp = None

from app.analysis.parser.base import LanguageAnalyzer
from app.analysis.parser.registry import register_analyzer
from app.analysis.symbols.models import (
    CallRelation,
    ImportRelation,
    Location,
    ResolutionStatus,
    Symbol,
    SymbolType,
)


@register_analyzer("cpp")
@register_analyzer("c")  # Fixed: .c and .h files detected as "c" were crashing with ValueError
class CppAnalyzer(LanguageAnalyzer):
    def __init__(self) -> None:
        if tree_sitter_cpp:
            self.lang = tree_sitter.Language(tree_sitter_cpp.language())
            self.parser = tree_sitter.Parser(self.lang)
        else:
            self.lang = None
            self.parser = None

    def parse(self, source_code: str, file_path: str) -> Any:
        # Fixed: guard against None parser when tree-sitter-cpp binary is unavailable
        if self.parser is None:
            return None
        return self.parser.parse(bytes(source_code, "utf8"))


    def _get_location(self, node: Any) -> Location:
        return Location(
            start_point=node.start_point,
            end_point=node.end_point,
            start_byte=node.start_byte,
            end_byte=node.end_byte,
        )

    def extract_symbols(
        self, tree: Any, source_code: str, file_path: str, repo_version_id: str
    ) -> list[Symbol]:
        symbols: list[Symbol] = []
        source_bytes = source_code.encode("utf8")

        def walk(node: Any, parent_name: str | None = None) -> None:
            if node.type in ("class_specifier", "struct_specifier"):
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = source_bytes[name_node.start_byte : name_node.end_byte].decode("utf8")
                    stype = SymbolType.STRUCT if node.type == "struct_specifier" else SymbolType.CLASS
                    symbols.append(
                        Symbol(
                            name=name,
                            symbol_type=stype,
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
                decl_node = node.child_by_field_name("declarator")
                if decl_node:
                    name = source_bytes[decl_node.start_byte : decl_node.end_byte].decode("utf8")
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

        def walk(node: Any) -> None:
            if node.type == "preproc_include":
                path_node = node.child_by_field_name("path")
                if path_node:
                    mod_name = source_bytes[path_node.start_byte : path_node.end_byte].decode("utf8").strip("<>\"")
                    imports.append(
                        ImportRelation(
                            source_file=file_path,
                            target_module=mod_name,
                            imported_symbols=[],
                            is_absolute=True,
                            location=self._get_location(node),
                            resolution_status=ResolutionStatus.UNRESOLVED,
                        )
                    )
            for child in node.children:
                walk(child)

        walk(tree.root_node)
        return imports

    def extract_calls(self, tree: Any, source_code: str, file_path: str) -> list[CallRelation]:
        calls: list[CallRelation] = []
        source_bytes = source_code.encode("utf8")

        def walk(node: Any) -> None:
            if node.type == "call_expression":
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
