import uuid
import re
from typing import List
from app.analysis.database_analysis.models import SqlQueryData


_STOP_TABLES = {
    "a", "an", "the", "this", "that", "it", "ui", "cache", "list",
    "null", "none", "true", "false", "select", "where", "values", "set",
}


class RawSQLExtractor:
    def __init__(self) -> None:
        self.sql_patterns = (
            ("SELECT", re.compile(r"(?i)\bSELECT\s+[\w\*,\s\.\(\)]+?\s+FROM\s+([a-zA-Z_][a-zA-Z0-9_\.]*)")),
            ("INSERT", re.compile(r"(?i)\bINSERT\s+INTO\s+([a-zA-Z_][a-zA-Z0-9_\.]*)")),
            ("UPDATE", re.compile(r"(?i)\bUPDATE\s+([a-zA-Z_][a-zA-Z0-9_\.]*)\s+SET\b")),
            ("DELETE", re.compile(r"(?i)\bDELETE\s+FROM\s+([a-zA-Z_][a-zA-Z0-9_\.]*)")),
        )

    async def extract_raw_sql(self, source_code: str, file_path: str) -> List[SqlQueryData]:
        queries: List[SqlQueryData] = []
        for i, line in enumerate(source_code.splitlines(), start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith(("#", "--", "//", "/*", "*")):
                continue
            for operation, pattern in self.sql_patterns:
                match = pattern.search(stripped)
                if not match:
                    continue
                table = match.group(1)
                if table.lower() in _STOP_TABLES:
                    continue
                queries.append(
                    SqlQueryData(
                        query_id=uuid.uuid4(),
                        query_string=stripped,
                        operation_type=operation,
                        tables_involved=[table],
                        file_path=file_path,
                        line_number=i,
                    )
                )
                break
        return queries
