import ast
import uuid
from typing import List, Dict, Any
from app.analysis.database_analysis.models import DatabaseEntityData, SqlQueryData


class SQLAlchemyExtractor:
    def __init__(self) -> None:
        pass

    async def extract_models(self, ast_data: Dict[str, Any], file_path: str) -> List[DatabaseEntityData]:
        entities = []
        for cls in ast_data.get("classes", []):
            if "Base" in cls.get("bases", []):
                table_name = cls.get("table_name", cls.get("name", "unknown").lower())
                entities.append(
                    DatabaseEntityData(
                        entity_id=uuid.uuid4(),
                        name=cls.get("name", "unknown"),
                        table_name=table_name,
                        file_path=file_path,
                        line_number=cls.get("line_number", 0),
                        columns=cls.get("columns", []),
                        framework="sqlalchemy",
                    )
                )
        return entities

    def extract_models_from_source(self, source_code: str, file_path: str) -> List[DatabaseEntityData]:
        entities: List[DatabaseEntityData] = []
        try:
            tree = ast.parse(source_code, filename=file_path)
        except SyntaxError:
            return entities

        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [
                b.id if isinstance(b, ast.Name) else (b.attr if isinstance(b, ast.Attribute) else "")
                for b in node.bases
            ]
            if not any(b in {"Base", "DeclarativeBase", "Model"} for b in bases):
                continue

            table_name = node.name.lower()
            columns: List[str] = []
            for stmt in node.body:
                if isinstance(stmt, ast.Assign):
                    for tgt in stmt.targets:
                        if isinstance(tgt, ast.Name) and tgt.id == "__tablename__":
                            if isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                                table_name = stmt.value.value
                        elif isinstance(tgt, ast.Name) and isinstance(stmt.value, ast.Call):
                            fn = stmt.value.func.id if isinstance(stmt.value.func, ast.Name) else (
                                stmt.value.func.attr if isinstance(stmt.value.func, ast.Attribute) else ""
                            )
                            if fn in {"Column", "mapped_column"}:
                                columns.append(tgt.id)
                elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                    if isinstance(stmt.value, ast.Call):
                        fn = stmt.value.func.id if isinstance(stmt.value.func, ast.Name) else (
                            stmt.value.func.attr if isinstance(stmt.value.func, ast.Attribute) else ""
                        )
                        if fn in {"Column", "mapped_column"}:
                            columns.append(stmt.target.id)

            entities.append(
                DatabaseEntityData(
                    entity_id=uuid.uuid4(),
                    name=node.name,
                    table_name=table_name,
                    file_path=file_path,
                    line_number=node.lineno,
                    columns=columns,
                    framework="sqlalchemy",
                )
            )
        return entities

    async def extract_queries(self, ast_data: Dict[str, Any], file_path: str) -> List[SqlQueryData]:
        queries = []
        for call in ast_data.get("method_calls", []):
            if call.get("name") in ["select", "insert", "update", "delete"]:
                queries.append(
                    SqlQueryData(
                        query_id=uuid.uuid4(),
                        query_string=f"{call.get('name')} {call.get('args', '')}",
                        operation_type=call.get("name").upper(),
                        tables_involved=[call.get("args", "unknown")],
                        file_path=file_path,
                        line_number=call.get("line_number", 0),
                    )
                )
        return queries
