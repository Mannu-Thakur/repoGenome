"""Models for symbol extraction."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class SymbolType(str, Enum):
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"
    INTERFACE = "interface"
    STRUCT = "struct"
    VARIABLE = "variable"
    DECORATOR = "decorator"


class ResolutionStatus(str, Enum):
    RESOLVED = "RESOLVED"
    PARTIAL = "PARTIAL"
    UNRESOLVED = "UNRESOLVED"
    EXTERNAL = "EXTERNAL"


@dataclass
class Location:
    start_point: tuple[int, int]
    end_point: tuple[int, int]
    start_byte: int
    end_byte: int


@dataclass
class Symbol:
    name: str
    symbol_type: SymbolType
    location: Location
    file_path: str
    repo_version_id: str
    code_snippet: str
    docstring: Optional[str] = None
    parent_name: Optional[str] = None
    is_exported: bool = False
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass
class ImportRelation:
    source_file: str
    target_module: str
    imported_symbols: list[str]
    is_absolute: bool
    location: Location
    alias: Optional[str] = None
    resolution_status: ResolutionStatus = ResolutionStatus.UNRESOLVED
    aliases: dict[str, str] = field(default_factory=dict)


@dataclass
class CallRelation:
    source_file: str
    caller_symbol: Optional[str]
    callee_name: str
    location: Location


@dataclass
class TypeRelation:
    source_file: str
    source_symbol: str
    target_type: str
    relation_type: str  # e.g., 'implements', 'extends', 'returns', 'param'
    location: Location


@dataclass
class ParsedFile:
    file_path: str
    repo_version_id: str
    language: str
    symbols: list[Symbol]
    imports: list[ImportRelation]
    calls: list[CallRelation]
    types: list[TypeRelation] = field(default_factory=list)
    parsed_successfully: bool = False
