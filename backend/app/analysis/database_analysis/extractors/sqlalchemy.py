import uuid
from typing import List, Dict, Any
from app.analysis.database_analysis.models import DatabaseEntityData, SqlQueryData

class SQLAlchemyExtractor:
    def __init__(self) -> None:
        pass

    async def extract_models(self, ast_data: Dict[str, Any], file_path: str) -> List[DatabaseEntityData]:
        entities = []
        
        if "classes" in ast_data:
            for cls in ast_data["classes"]:
                if "Base" in cls.get("bases", []):
                    table_name = cls.get("table_name", cls.get("name").lower())
                    columns = cls.get("columns", [])
                    
                    entity = DatabaseEntityData(
                        entity_id=uuid.uuid4(),
                        name=cls.get("name"),
                        table_name=table_name,
                        file_path=file_path,
                        line_number=cls.get("line_number", 0),
                        columns=columns,
                        framework="sqlalchemy"
                    )
                    entities.append(entity)
                    
        return entities

    async def extract_queries(self, ast_data: Dict[str, Any], file_path: str) -> List[SqlQueryData]:
        queries = []
        
        if "method_calls" in ast_data:
            for call in ast_data["method_calls"]:
                if call.get("name") in ["select", "insert", "update", "delete"]:
                    query = SqlQueryData(
                        query_id=uuid.uuid4(),
                        query_string=f"{call.get('name')} {call.get('args', '')}",
                        operation_type=call.get("name").upper(),
                        tables_involved=[call.get("args", "unknown")],
                        file_path=file_path,
                        line_number=call.get("line_number", 0)
                    )
                    queries.append(query)
                    
        return queries
