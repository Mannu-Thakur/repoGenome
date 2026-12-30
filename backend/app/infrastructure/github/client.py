import httpx
from typing import Any
import time
from urllib.parse import quote
from app.core.exceptions import GitHubAPIError, NotFoundError
import structlog

logger = structlog.get_logger(__name__)


def _validate_segment(value: str, label: str) -> str:
    clean = (value or "").strip()
    if not clean or clean in {".", ".."} or "/" in clean or "\\" in clean or "\x00" in clean:
        raise GitHubAPIError(github_status=400, detail=f'Invalid GitHub {label}: {value!r}')
    return quote(clean, safe="")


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

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        url = f'{self.BASE_URL}{path}'
        resp = await self._client.request(method, url, **kwargs)

        # Check rate limit headers
        try:
            remaining = int(resp.headers.get('X-RateLimit-Remaining', '1000'))
        except ValueError:
            remaining = 1000
        if remaining < 10:
            try:
                reset_at = int(resp.headers.get('X-RateLimit-Reset', '0'))
            except ValueError:
                reset_at = 0
            wait_secs = max(0, reset_at - int(time.time()))
            logger.warning('github.rate_limit_low', remaining=remaining, wait_secs=wait_secs)

        if resp.status_code == 404:
            raise NotFoundError(f'GitHub resource not found: {path}')
        if resp.status_code >= 500:
            raise GitHubAPIError(github_status=resp.status_code, detail=f'GitHub API error {resp.status_code}')
        if resp.status_code >= 400:
            raise GitHubAPIError(github_status=resp.status_code, detail=f'GitHub API client error {resp.status_code}: {resp.text}')
        return resp

    @staticmethod
    def _json(response: httpx.Response) -> object:
        try:
            return response.json()
        except ValueError as exc:
            raise GitHubAPIError(github_status=502, detail="GitHub returned invalid JSON") from exc

    async def _list_pages(
        self, path: str, params: dict[str, str | int],
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        page = 1
        while True:
            response = await self._request("GET", path, params=params)
            data = self._json(response)
            if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
                raise GitHubAPIError(github_status=502, detail="Expected a GitHub results list")
            rows.extend(data)
            if not data or 'rel="next"' not in response.headers.get("Link", ""):
                return rows
            # Keep the authenticated request on the original repository endpoint.
            page += 1
            params = {**params, "page": page}

    async def get_repository(self, owner: str, repo: str) -> dict[str, Any]:
        safe_owner = _validate_segment(owner, 'owner')
        safe_repo = _validate_segment(repo, 'repo')
        response = await self._request('GET', f'/repos/{safe_owner}/{safe_repo}')
        result = self._json(response)
        if not isinstance(result, dict):
            raise GitHubAPIError(github_status=502, detail="Expected a GitHub repository object")
        return result

    async def list_branches(self, owner: str, repo: str) -> list[dict[str, Any]]:
        safe_owner = _validate_segment(owner, 'owner')
        safe_repo = _validate_segment(repo, 'repo')
        return await self._list_pages(f'/repos/{safe_owner}/{safe_repo}/branches', params={'per_page': 100})

    async def list_commits(self, owner: str, repo: str, branch: str, since: str | None = None, until: str | None = None) -> list[dict[str, Any]]:
        safe_owner = _validate_segment(owner, 'owner')
        safe_repo = _validate_segment(repo, 'repo')
        params: dict[str, str | int] = {'sha': branch, 'per_page': 100}
        if since:
            params['since'] = since
        if until:
            params['until'] = until
        return await self._list_pages(f'/repos/{safe_owner}/{safe_repo}/commits', params=params)

    async def get_archive_link(self, owner: str, repo: str, ref: str) -> str:
        """Returns download URL for tarball. GitHub redirects so we return the Location header."""
        safe_owner = _validate_segment(owner, 'owner')
        safe_repo = _validate_segment(repo, 'repo')
        safe_ref = quote((ref or '').strip(), safe='')
        if not safe_ref:
            raise GitHubAPIError(github_status=400, detail='Invalid GitHub ref')
        url = f'{self.BASE_URL}/repos/{safe_owner}/{safe_repo}/tarball/{safe_ref}'
        resp = await self._client.get(url, follow_redirects=False)
        location = resp.headers.get('Location')
        if resp.status_code in (301, 302, 303, 307, 308) and isinstance(location, str) and location:
            return location
        raise GitHubAPIError(github_status=resp.status_code, detail=f'Failed to get archive link for {owner}/{repo}@{ref}')

    async def close(self) -> None:
        await self._client.aclose()
