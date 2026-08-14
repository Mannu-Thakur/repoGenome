import httpx
import time
from app.core.exceptions import GitHubAPIError, NotFoundError
import structlog

logger = structlog.get_logger(__name__)

class GitHubClient:
    BASE_URL = 'https://api.github.com'
    
    def __init__(self, token: str):
        self._token = token
        self._client = httpx.AsyncClient(
            headers={
                'Authorization': f'Bearer {token}',
                'Accept': 'application/vnd.github+json',
                'X-GitHub-Api-Version': '2022-11-28',
            },
            timeout=30.0,
        )
    
    async def _request(self, method: str, path: str, **kwargs) -> dict:
        url = f'{self.BASE_URL}{path}'
        resp = await self._client.request(method, url, **kwargs)
        
        # Check rate limit headers
        remaining = int(resp.headers.get('X-RateLimit-Remaining', '1000'))
        if remaining < 10:
            reset_at = int(resp.headers.get('X-RateLimit-Reset', '0'))
            wait_secs = max(0, reset_at - int(time.time()))
            logger.warning('github.rate_limit_low', remaining=remaining, wait_secs=wait_secs)
        
        if resp.status_code == 404:
            raise NotFoundError(f'GitHub resource not found: {path}')
        if resp.status_code >= 500:
            raise GitHubAPIError(f'GitHub API error {resp.status_code}', github_status=resp.status_code)
        if resp.status_code >= 400:
            raise GitHubAPIError(f'GitHub API client error {resp.status_code}: {resp.text}', github_status=resp.status_code)
        return resp.json()
    
    async def get_repository(self, owner: str, repo: str) -> dict:
        return await self._request('GET', f'/repos/{owner}/{repo}')
    
    async def list_branches(self, owner: str, repo: str) -> list[dict]:
        return await self._request('GET', f'/repos/{owner}/{repo}/branches?per_page=100')
    
    async def list_commits(self, owner: str, repo: str, branch: str, since: str | None = None, until: str | None = None) -> list[dict]:
        params = f'sha={branch}&per_page=100'
        if since: params += f'&since={since}'
        if until: params += f'&until={until}'
        return await self._request('GET', f'/repos/{owner}/{repo}/commits?{params}')
    
    async def get_archive_link(self, owner: str, repo: str, ref: str) -> str:
        """Returns download URL for tarball. GitHub redirects so we return the Location header."""
        url = f'{self.BASE_URL}/repos/{owner}/{repo}/tarball/{ref}'
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=self._client.headers, follow_redirects=False)
            if resp.status_code in (301, 302, 307):
                return resp.headers['Location']
        raise GitHubAPIError(f'Failed to get archive link for {owner}/{repo}@{ref}')

    async def close(self):
        await self._client.aclose()
