from starlette.responses import Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.config import settings

MAX_JSON_REQUEST_BYTES = 10 * 1024 * 1024  # 10 MB for non-upload API requests
_UPLOAD_PATHS = {"/api/v1/repositories/upload"}


class RequestSizeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path.rstrip("/")
        if request.method.upper() == "POST" and path in _UPLOAD_PATHS:
            max_bytes = settings.security.max_upload_size_mb * 1024 * 1024
        else:
            max_bytes = min(MAX_JSON_REQUEST_BYTES, settings.security.max_upload_size_mb * 1024 * 1024)

        content_length_header = request.headers.get("Content-Length")
        if content_length_header:
            try:
                content_length = int(content_length_header)
                if content_length < 0:
                    return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header"})
                if content_length > max_bytes:
                    return JSONResponse(status_code=413, content={"detail": "Payload Too Large"})
            except (ValueError, TypeError):
                pass

        return await call_next(request)

