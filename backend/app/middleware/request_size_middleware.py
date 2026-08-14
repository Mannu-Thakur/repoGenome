from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.config import settings

class RequestSizeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        max_bytes = settings.security.max_upload_size_mb * 1024 * 1024
        
        content_length_header = request.headers.get("Content-Length")
        if content_length_header:
            try:
                content_length = int(content_length_header)
                if content_length > max_bytes:
                    return JSONResponse(status_code=413, content={"detail": "Payload Too Large"})
            except (ValueError, TypeError):
                # Malformed Content-Length header – let the request through
                pass
                
        return await call_next(request)

