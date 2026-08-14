import jwt
import time
import httpx
from app.core.config import settings
from app.core.exceptions import GitHubAPIError
from app.infrastructure.redis.cache import cache

class GitHubAppAuth:
    def _create_app_jwt(self) -> str:
        """Create JWT for GitHub App authentication. Valid 10 minutes."""
        now = int(time.time())
        payload = {"iat": now - 60, "exp": now + 600, "iss": settings.github.app_id}
        private_key = settings.github.app_private_key
        if not private_key:
            raise GitHubAPIError('GitHub App private key not configured')
        return jwt.encode(payload, private_key, algorithm='RS256')
    
    async def get_installation_token(self, installation_id: str) -> str:
        """Get an installation access token, cached in Redis."""
        # Check Redis cache first
        cache_key = f'gh_token:{installation_id}'
        cached = await cache.get(cache_key)
        if cached:
            return cached
        
        # Generate new token via GitHub API
        app_jwt = self._create_app_jwt()
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f'https://api.github.com/app/installations/{installation_id}/access_tokens',
                headers={
                    'Authorization': f'Bearer {app_jwt}',
                    'Accept': 'application/vnd.github+json',
                    'X-GitHub-Api-Version': '2022-11-28',
                },
            )
            if resp.status_code != 201:
                raise GitHubAPIError(f'Failed to get installation token: {resp.status_code}', github_status=resp.status_code)
            data = resp.json()
            token = data['token']
            # Cache for 55 minutes (tokens expire at 60)
            await cache.set(cache_key, token, ttl=55 * 60)
            return token

github_app_auth = GitHubAppAuth()
