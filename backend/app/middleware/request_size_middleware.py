from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.config import settings

class RequestSizeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        max_bytes = settings.security.max_upload_size_mb * 1024 * 1024
        
        if request.headers.get("Content-Length"):
            content_length = int(request.headers.get("Content-Length"))
            if content_length > max_bytes:
                return JSONResponse(status_code=413, content={"detail": "Payload Too Large"})
                
        return await call_next(request)
