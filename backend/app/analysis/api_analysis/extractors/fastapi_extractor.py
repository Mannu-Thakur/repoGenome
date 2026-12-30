import ast
import uuid
from typing import List, Dict, Any
from app.analysis.api_analysis.models import ApiEndpointData, RouteHandler, AuthDependencyData

HTTP_METHODS = {"get", "post", "put", "delete", "patch", "head", "options"}


class FastAPIExtractor:
    def __init__(self) -> None:
        pass

    async def extract_endpoints(self, ast_data: Dict[str, Any], file_path: str) -> List[ApiEndpointData]:
        endpoints: List[ApiEndpointData] = []
        for decorator in ast_data.get("decorators", []):
            method_name = str(decorator.get("name", "")).lower()
            if method_name in HTTP_METHODS:
                handler = RouteHandler(
                    handler_name=decorator.get("func_name", "unknown"),
                    file_path=file_path,
                    line_number=decorator.get("line_number", 0),
                    auth_dependencies=[
                        AuthDependencyData(
                            dependency_name=dep,
                            file_path=file_path,
                            line_number=decorator.get("line_number", 0),
                        )
                        for dep in decorator.get("depends", [])
                    ],
                )
                endpoints.append(
                    ApiEndpointData(
                        endpoint_id=uuid.uuid4(),
                        path=decorator.get("path", "/"),
                        http_methods=[method_name.upper()],
                        handler=handler,
                        framework="fastapi",
                        request_model=decorator.get("request_model"),
                        response_model=decorator.get("response_model"),
                    )
                )
        return endpoints

    def extract_from_source(self, source_code: str, file_path: str) -> List[ApiEndpointData]:
        endpoints: List[ApiEndpointData] = []
        try:
            tree = ast.parse(source_code, filename=file_path)
        except SyntaxError:
            return endpoints

        # Detect router-level prefix: router = APIRouter(prefix="/...")
        router_prefixes: Dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                func_name = node.value.func.id if isinstance(node.value.func, ast.Name) else (
                    node.value.func.attr if isinstance(node.value.func, ast.Attribute) else ""
                )
                if func_name in {"APIRouter", "FastAPI"}:
                    prefix_val = ""
                    for kw in node.value.keywords:
                        if kw.arg == "prefix" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                            prefix_val = kw.value.value.rstrip("/")
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name):
                            router_prefixes[tgt.id] = prefix_val

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            depends_names: List[str] = []
            for default in list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]:
                if isinstance(default, ast.Call):
                    call_name = default.func.id if isinstance(default.func, ast.Name) else (
                        default.func.attr if isinstance(default.func, ast.Attribute) else ""
                    )
                    if call_name == "Depends" and default.args:
                        arg = default.args[0]
                        dep_name = arg.id if isinstance(arg, ast.Name) else (
                            arg.attr if isinstance(arg, ast.Attribute) else ast.unparse(arg)
                        )
                        depends_names.append(dep_name)

            for dec in node.decorator_list:
                if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                    continue
                method = dec.func.attr.lower()
                if method not in HTTP_METHODS and method != "api_route":
                    continue
                owner = dec.func.value.id if isinstance(dec.func.value, ast.Name) else ""
                if owner and owner not in router_prefixes and owner not in {"app", "router", "api_router"}:
                    continue

                options = {kw.arg: kw.value for kw in dec.keywords}
                path = dec.args[0] if dec.args else options.get("path")
                if not isinstance(path, ast.Constant) or not isinstance(path.value, str):
                    continue
                raw_path = path.value
                methods = [method.upper()]
                if method == "api_route":
                    declared = options.get("methods")
                    methods = ["GET"]
                    if isinstance(declared, (ast.List, ast.Tuple, ast.Set)):
                        methods = list(dict.fromkeys(
                            item.value.upper() for item in declared.elts
                            if isinstance(item, ast.Constant) and isinstance(item.value, str)
                        ))
                    elif declared is not None:
                        continue
                    if not methods:
                        continue
                prefix = router_prefixes.get(owner, "")
                full_path = f"{prefix}{raw_path}" if prefix else raw_path
                if not full_path:
                    full_path = "/"

                response_model = None
                for kw in dec.keywords:
                    if kw.arg == "response_model":
                        response_model = ast.unparse(kw.value)

                request_model = None
                for param in [*node.args.args, *node.args.kwonlyargs]:
                    if param.arg in {"request", "db", "session", "service", "current_user"}:
                        continue
                    if param.annotation is not None:
                        ann = ast.unparse(param.annotation)
                        if ann not in {"str", "int", "float", "bool", "dict", "list", "Request", "Response"}:
                            request_model = ann
                            break

                handler = RouteHandler(
                    handler_name=node.name,
                    file_path=file_path,
                    line_number=node.lineno,
                    auth_dependencies=[
                        AuthDependencyData(dependency_name=d, file_path=file_path, line_number=node.lineno)
                        for d in depends_names
                    ],
                )
                endpoints.append(
                    ApiEndpointData(
                        endpoint_id=uuid.uuid4(),
                        path=full_path,
                        http_methods=methods,
                        handler=handler,
                        framework="fastapi",
                        request_model=request_model,
                        response_model=response_model,
                    )
                )

        return endpoints
