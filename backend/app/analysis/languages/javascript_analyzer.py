"""Javascript analyzer."""
from typing import Any

from app.analysis.parser.base import TreeSitterAnalyzer
from app.analysis.parser.registry import register_analyzer
from app.analysis.symbols.models import (
    CallRelation,
    ImportRelation,
    Symbol,
    SymbolType,
)


@register_analyzer("javascript")
class JavascriptAnalyzer(TreeSitterAnalyzer):
    grammar = "javascript"

    def extract_symbols(
        self, tree: Any, source_code: str, file_path: str, repo_version_id: str
    ) -> list[Symbol]:
        symbols: list[Symbol] = []
        source_bytes = source_code.encode("utf8")

        def walk(node: Any, parent_name: str | None = None) -> None:
            if node.type in ("class_declaration", "abstract_class_declaration", "interface_declaration"):
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = source_bytes[name_node.start_byte : name_node.end_byte].decode("utf8")
                    symbols.append(
                        Symbol(
                            name=name,
                            symbol_type=SymbolType.INTERFACE if node.type == "interface_declaration" else SymbolType.CLASS,
                            location=self._get_location(node),
                            file_path=file_path,
                            repo_version_id=repo_version_id,
                            code_snippet=source_bytes[node.start_byte : node.end_byte].decode("utf8"),
                            parent_name=parent_name,
                            is_exported=bool(node.parent and node.parent.type == "export_statement"),
                            attributes={"default_export": bool(
                                node.parent and node.parent.type == "export_statement"
                                and any(child.type == "default" for child in node.parent.children)
                            )},
                        )
                    )
                    for child in node.children:
                        walk(child, name)
            elif node.type in (
                "function_declaration", "generator_function_declaration", "method_definition",
                "method_signature", "variable_declarator", "public_field_definition", "field_definition",
            ):
                name_node = node.child_by_field_name("name") or node.child_by_field_name("property")
                if node.type in ("variable_declarator", "public_field_definition", "field_definition"):
                    value = node.child_by_field_name("value")
                    if not value or value.type not in ("arrow_function", "function_expression", "generator_function"):
                        return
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
                            is_exported=bool(node.parent and node.parent.type == "export_statement"),
                            attributes={"default_export": bool(
                                node.parent and node.parent.type == "export_statement"
                                and any(child.type == "default" for child in node.parent.children)
                            )},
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
            src = None
            names: list[str] = []
            aliases: dict[str, str] = {}
            alias = None
            if node.type == "import_statement":
                src = node.child_by_field_name("source")
                for clause in node.named_children:
                    if clause.type != "import_clause":
                        continue
                    for part in clause.named_children:
                        if part.type == "namespace_import":
                            alias = text(part.named_children[-1])
                        elif part.type == "identifier":
                            # Default imports can have a different local name.
                            aliases[text(part)] = "default"
                        elif part.type == "named_imports":
                            for spec in part.named_children:
                                name_node = spec.child_by_field_name("name")
                                if not name_node:
                                    continue
                                name = text(name_node)
                                names.append(name)
                                local = spec.child_by_field_name("alias")
                                if local:
                                    aliases[text(local)] = name
            elif node.type == "call_expression":
                function = node.child_by_field_name("function")
                args = node.child_by_field_name("arguments")
                if function and function.type in ("identifier", "import") and text(function) in ("require", "import"):
                    if args and len(args.named_children) == 1 and args.named_children[0].type == "string":
                        src = args.named_children[0]
                        parent = node.parent
                        if parent and parent.type == "variable_declarator":
                            local_name = parent.child_by_field_name("name")
                            if local_name and local_name.type == "identifier":
                                alias = text(local_name)
            if src:
                module = text(src)[1:-1]
                imports.append(ImportRelation(
                    source_file=file_path, target_module=module, imported_symbols=names,
                    is_absolute=not module.startswith("."), location=self._get_location(node),
                    alias=alias, aliases=aliases,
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
