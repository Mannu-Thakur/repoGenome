import re
import uuid
from typing import List, Dict, Any
from app.analysis.api_analysis.models import ApiEndpointData, RouteHandler

_CLASS_MAPPING_RE = re.compile(r"""@RequestMapping\s*\(\s*(?:value\s*=\s*|path\s*=\s*)?['"]([^'"]+)['"]""")
_METHOD_MAPPING_RE = re.compile(
    r"""@(Get|Post|Put|Delete|Patch|Request)Mapping(?:\s*\(([^)]*)\))?"""
)
_PATH_ARG_RE = re.compile(r"""['"]([^'"]+)['"]""")
_METHOD_ARG_RE = re.compile(r"""RequestMethod\.(GET|POST|PUT|DELETE|PATCH)""")
_JAVA_METHOD_RE = re.compile(r"""(?:public|private|protected)\s+[\w<>\[\],\s]+\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(""")


class SpringExtractor:
    def __init__(self) -> None:
        pass

    async def extract_endpoints(self, ast_data: Dict[str, Any], file_path: str) -> List[ApiEndpointData]:
        endpoints = []
        for annotation in ast_data.get("annotations", []):
            if annotation.get("name") in ["GetMapping", "PostMapping", "PutMapping", "DeleteMapping", "PatchMapping", "RequestMapping"]:
                handler = RouteHandler(
                    handler_name=annotation.get("method_name", "unknown"),
                    file_path=file_path,
                    line_number=annotation.get("line_number", 0),
                )
                method = annotation.get("name").replace("Mapping", "").upper()
                if method == "REQUEST":
                    method = annotation.get("method_arg", "GET").upper()
                endpoints.append(
                    ApiEndpointData(
                        endpoint_id=uuid.uuid4(),
                        path=annotation.get("path", "/"),
                        http_methods=[method],
                        handler=handler,
                        framework="spring_boot",
                    )
                )
        return endpoints

    def extract_from_source(self, source_code: str, file_path: str) -> List[ApiEndpointData]:
        endpoints: List[ApiEndpointData] = []
        lines = source_code.splitlines()
        class_prefix = ""
        seen_class = False

        for i, line in enumerate(lines):
            stripped = line.strip()
            if not seen_class:
                cm = _CLASS_MAPPING_RE.search(stripped)
                if cm:
                    class_prefix = cm.group(1).rstrip("/")
                    continue
                if "class " in stripped:
                    seen_class = True
                    continue

            mm = _METHOD_MAPPING_RE.search(stripped)
            if not mm:
                continue

            kind = mm.group(1).upper()
            args = mm.group(2) or ""
            path_match = _PATH_ARG_RE.search(args)
            sub_path = path_match.group(1) if path_match else ""
            if kind == "REQUEST":
                m_arg = _METHOD_ARG_RE.search(args)
                http_method = m_arg.group(1) if m_arg else "GET"
            else:
                http_method = kind

            handler_name = "unknown"
            for look_ahead in lines[i + 1 : min(i + 5, len(lines))]:
                jm = _JAVA_METHOD_RE.search(look_ahead)
                if jm:
                    handler_name = jm.group(1)
                    break

            full_path = f"{class_prefix}{sub_path}" if class_prefix else (sub_path or "/")
            endpoints.append(
                ApiEndpointData(
                    endpoint_id=uuid.uuid4(),
                    path=full_path or "/",
                    http_methods=[http_method],
                    handler=RouteHandler(
                        handler_name=handler_name,
                        file_path=file_path,
                        line_number=i + 1,
                    ),
                    framework="spring_boot",
                )
            )

        return endpoints
