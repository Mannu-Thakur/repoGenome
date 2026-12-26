import re
import uuid
from typing import List, Dict, Any
from app.analysis.api_analysis.models import ApiEndpointData, RouteHandler

_EXPRESS_ROUTE_RE = re.compile(
    r"""\b(app|router)\.(get|post|put|delete|patch|head|options)\s*\(\s*['"]([^'"]+)['"](?:\s*,\s*([a-zA-Z_$][a-zA-Z0-9_$]*))?""",
    re.IGNORECASE,
)


class ExpressExtractor:
    def __init__(self) -> None:
        pass

    async def extract_endpoints(self, ast_data: Dict[str, Any], file_path: str) -> List[ApiEndpointData]:
        endpoints = []
        for call in ast_data.get("method_calls", []):
            if call.get("name") in ["get", "post", "put", "delete", "patch"] and call.get("object") in ["app", "router"]:
                handler = RouteHandler(
                    handler_name=call.get("callback_name", "anonymous"),
                    file_path=file_path,
                    line_number=call.get("line_number", 0),
                )
                endpoints.append(
                    ApiEndpointData(
                        endpoint_id=uuid.uuid4(),
                        path=call.get("path", "/"),
                        http_methods=[call.get("name", "get").upper()],
                        handler=handler,
                        framework="express",
                    )
                )
        return endpoints

    def extract_from_source(self, source_code: str, file_path: str) -> List[ApiEndpointData]:
        endpoints: List[ApiEndpointData] = []
        for line_no, line in enumerate(source_code.splitlines(), start=1):
            for match in _EXPRESS_ROUTE_RE.finditer(line):
                method = match.group(2).upper()
                route_path = match.group(3)
                callback = match.group(4) or "anonymous"
                endpoints.append(
                    ApiEndpointData(
                        endpoint_id=uuid.uuid4(),
                        path=route_path,
                        http_methods=[method],
                        handler=RouteHandler(
                            handler_name=callback,
                            file_path=file_path,
                            line_number=line_no,
                        ),
                        framework="express",
                    )
                )
        return endpoints
