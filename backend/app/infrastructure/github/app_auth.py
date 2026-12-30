import time
import httpx
try:
    from jose import jwt
except ImportError:  # pragma: no cover
    import jwt

from app.core.config import settings
from app.core.exceptions import GitHubAPIError
from app.infrastructure.redis.cache import cache


class GitHubAppAuth:
    def _create_app_jwt(self) -> str:
        """Create JWT for GitHub App authentication. Valid 10 minutes."""
        if not settings.github.app_id:
            raise GitHubAPIError(github_status=500, detail='GitHub App ID not configured')
        now = int(time.time())
        payload = {"iat": now - 60, "exp": now + 600, "iss": settings.github.app_id}
        private_key = settings.github.app_private_key
        if not private_key:
            raise GitHubAPIError(github_status=500, detail='GitHub App private key not configured')
        token: str = jwt.encode(payload, private_key, algorithm='RS256')
        return token

    async def get_installation_token(self, installation_id: str) -> str:
        """Get an installation access token, cached in Redis."""
        clean_id = str(installation_id or "").strip()
        if not clean_id or not clean_id.isdigit():
            raise GitHubAPIError(github_status=400, detail=f'Invalid GitHub installation_id: {installation_id!r}')

        # Check Redis cache first
        cache_key = f'gh_token:{clean_id}'
        cached = await cache.get(cache_key)
        if isinstance(cached, str) and cached:
            return cached

        # Generate new token via GitHub API
        app_jwt = self._create_app_jwt()
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f'https://api.github.com/app/installations/{clean_id}/access_tokens',
                headers={
                    'Authorization': f'Bearer {app_jwt}',
                    'Accept': 'application/vnd.github+json',
                    'X-GitHub-Api-Version': '2022-11-28',
                },
            )
            if resp.status_code != 201:
                raise GitHubAPIError(github_status=resp.status_code, detail=f'Failed to get installation token: {resp.status_code}')
            try:
                data = resp.json()
            except ValueError as exc:
                raise GitHubAPIError(github_status=502, detail="Invalid installation response") from exc
            token = data.get('token') if isinstance(data, dict) else None
            if not isinstance(token, str) or not token:
                raise GitHubAPIError(github_status=502, detail='GitHub installation token response missing token field')
            # Cache for 55 minutes (tokens expire at 60)
            await cache.set(cache_key, token, ttl=55 * 60)
            return token


github_app_auth = GitHubAppAuth()
