import uuid
import re
from typing import List, Dict, Any
from app.analysis.database_analysis.models import SqlQueryData

class RawSQLExtractor:
    def __init__(self) -> None:
        self.sql_pattern = re.compile(r"(?i)\b(SELECT|INSERT|UPDATE|DELETE)\b.*?\bFROM|INTO|UPDATE\b\s+([a-zA-Z0-9_]+)")

    async def extract_raw_sql(self, source_code: str, file_path: str) -> List[SqlQueryData]:
        queries = []
        lines = source_code.splitlines()
        
        for i, line in enumerate(lines):
            match = self.sql_pattern.search(line)
            if match:
                operation = match.group(1).upper()
                table = match.group(2)
                
                query = SqlQueryData(
                    query_id=uuid.uuid4(),
                    query_string=line.strip(),
                    operation_type=operation,
                    tables_involved=[table],
                    file_path=file_path,
                    line_number=i + 1
                )
                queries.append(query)
                
        return queries
