import time
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from app.core.logging import get_logger, request_id_var
from app.core.telemetry import http_requests_total, http_request_duration_seconds

logger = get_logger(__name__)

class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start_time = time.time()
        
        response = None
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
        finally:
            duration_ms = (time.time() - start_time) * 1000
            req_id = request_id_var.get()
            
            logger.info(
                "HTTP Request",
                method=request.method,
                path=request.url.path,
                status_code=status_code,
                duration_ms=round(duration_ms, 2),
                request_id=req_id,
                user_agent=request.headers.get("User-Agent", "")
            )
            
            route = request.scope.get("route")
            metric_path = getattr(route, "path", None) or "unmatched"
            http_requests_total.labels(method=request.method, path=metric_path, status=status_code).inc()
            http_request_duration_seconds.labels(method=request.method, path=metric_path).observe(duration_ms / 1000)
            
        return response
