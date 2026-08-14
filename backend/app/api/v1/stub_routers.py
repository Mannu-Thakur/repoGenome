from fastapi import APIRouter

stub_tags = [
    "projects", "repositories", "indexes", "jobs", "graph", "symbols", 
    "dependencies", "impact", "risks", "git", "webhooks", "queries", "chat"
]

routers = []
for tag in stub_tags:
    router = APIRouter(tags=[tag])
    @router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def not_implemented(path: str):
        from fastapi import HTTPException
        raise HTTPException(status_code=501, detail=f"The {tag} endpoint is in progress.")
    routers.append(router)
