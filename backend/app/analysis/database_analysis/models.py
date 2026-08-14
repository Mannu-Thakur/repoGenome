import uuid
from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class DatabaseEntityData:
    entity_id: uuid.UUID
    name: str
    table_name: str
    file_path: str
    line_number: int
    columns: List[str] = field(default_factory=list)
    framework: str = "raw"

@dataclass
class DatabaseAccessRelation:
    caller_id: uuid.UUID
    entity_id: uuid.UUID
    operation: str  # READ, WRITE, UPDATE, DELETE
    file_path: str
    line_number: int

@dataclass
class SqlQueryData:
    query_id: uuid.UUID
    query_string: str
    operation_type: str
    tables_involved: List[str] = field(default_factory=list)
    file_path: str = ""
    line_number: int = 0
