import uuid
from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class AuthDependencyData:
    dependency_name: str
    file_path: str
    line_number: int

@dataclass
class RouteHandler:
    handler_name: str
    file_path: str
    line_number: int
    auth_dependencies: List[AuthDependencyData] = field(default_factory=list)

@dataclass
class ApiEndpointData:
    endpoint_id: uuid.UUID
    path: str
    http_methods: List[str]
    handler: RouteHandler
    framework: str
    request_model: Optional[str] = None
    response_model: Optional[str] = None
