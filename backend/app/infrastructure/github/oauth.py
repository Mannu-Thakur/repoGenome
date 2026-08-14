import httpx
import urllib.parse
from app.core.config import settings
from app.core.exceptions import GitHubAPIError

class GitHubOAuth:
    AUTHORIZE_URL = 'https://github.com/login/oauth/authorize'
    TOKEN_URL = 'https://github.com/login/oauth/access_token'
    
    def get_authorization_url(self, state: str, scopes: list[str] = None) -> str:
        scopes = scopes or ['repo', 'read:user', 'user:email']
        params = {
            'client_id': settings.github.client_id,
            'redirect_uri': 'http://localhost:8000/api/v1/auth/github/callback',
            'scope': ' '.join(scopes),
            'state': state,
        }
        return self.AUTHORIZE_URL + '?' + urllib.parse.urlencode(params)
    
    async def exchange_code(self, code: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                self.TOKEN_URL,
                data={'client_id': settings.github.client_id, 'client_secret': settings.github.client_secret, 'code': code},
                headers={'Accept': 'application/json'},
            )
            data = resp.json()
            if 'error' in data:
                raise GitHubAPIError(f'OAuth exchange failed: {data.get("error_description", data["error"])}')
            return data

github_oauth = GitHubOAuth()
