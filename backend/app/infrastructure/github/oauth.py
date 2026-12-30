import httpx
import urllib.parse
from app.core.config import settings
from app.core.exceptions import GitHubAPIError

class GitHubOAuth:
    AUTHORIZE_URL = 'https://github.com/login/oauth/authorize'
    TOKEN_URL = 'https://github.com/login/oauth/access_token'

    def get_authorization_url(self, state: str, scopes: list[str] | None = None) -> str:
        scopes = scopes or ['repo', 'read:user', 'user:email']
        params = {
            'client_id': settings.github.client_id,
            'redirect_uri': settings.github.oauth_redirect_uri,
            'scope': ' '.join(scopes),
            'state': state,
        }
        return self.AUTHORIZE_URL + '?' + urllib.parse.urlencode(params)

    async def exchange_code(self, code: str) -> dict[str, object]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                self.TOKEN_URL,
                data={
                    'client_id': settings.github.client_id,
                    'client_secret': settings.github.client_secret,
                    'code': code,
                },
                headers={'Accept': 'application/json'},
            )
            if resp.status_code >= 400:
                raise GitHubAPIError(
                    github_status=resp.status_code,
                    detail=f'OAuth exchange failed with HTTP {resp.status_code}',
                )
            try:
                data = resp.json()
            except ValueError as err:
                raise GitHubAPIError(github_status=502, detail='OAuth exchange returned invalid JSON') from err
            if not isinstance(data, dict):
                raise GitHubAPIError(github_status=502, detail='OAuth exchange returned an invalid response')
            if 'error' in data:
                raise GitHubAPIError(github_status=400, detail=f'OAuth exchange failed: {data.get("error_description", data["error"])}')
            return data

github_oauth = GitHubOAuth()
