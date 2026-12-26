import uuid
import re
from typing import List
from app.analysis.database_analysis.models import SqlQueryData


class RawSQLExtractor:
    def __init__(self) -> None:
        self.sql_pattern = re.compile(
            r"(?i)\b(SELECT|INSERT|UPDATE|DELETE)\b.*?\b(?:FROM|INTO|UPDATE)\s+([a-zA-Z_][a-zA-Z0-9_\.]*)"
        )

    async def extract_raw_sql(self, source_code: str, file_path: str) -> List[SqlQueryData]:
        queries: List[SqlQueryData] = []
        for i, line in enumerate(source_code.splitlines(), start=1):
            match = self.sql_pattern.search(line)
            if match:
                operation = match.group(1).upper()
                table = match.group(2)
                queries.append(
                    SqlQueryData(
                        query_id=uuid.uuid4(),
                        query_string=line.strip(),
                        operation_type=operation,
                        tables_involved=[table],
                        file_path=file_path,
                        line_number=i,
                    )
                )
        return queries
