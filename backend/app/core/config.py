from pydantic import AnyUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal, Any
import os

class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='DB_')
    url: str = ''
    pool_size: int = 20
    max_overflow: int = 10
    pool_timeout: float = 30.0
    pool_recycle: int = 3600

class RedisSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='REDIS_')
    url: str = ''
    max_connections: int = 50
    socket_timeout: float = 5.0
    socket_connect_timeout: float = 5.0
    retry_on_timeout: bool = True

class Neo4jSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='NEO4J_')
    uri: str = 'bolt://localhost:7687'
    username: str = 'neo4j'
    password: str = 'password'
    max_connection_pool_size: int = 50
    connection_timeout: float = 30.0

class GitHubSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='GITHUB_')
    app_id: str | None = None
    app_private_key_path: str | None = None
    app_webhook_secret: str | None = None
    client_id: str | None = None
    client_secret: str | None = None
    oauth_redirect_uri: str = 'http://localhost:8000/api/v1/auth/github/callback'

    @property
    def app_private_key(self) -> str | None:
        if self.app_private_key_path and os.path.exists(self.app_private_key_path):
            with open(self.app_private_key_path) as f:
                return f.read()
        return None

class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='LLM_')
    provider: Literal['openai', 'anthropic', 'groq'] = 'openai'
    model: str = 'gpt-4o'
    api_key: str | None = None
    max_tokens: int = 4096
    temperature: float = 0.1
    timeout_seconds: float = 60.0
    max_retries: int = 3
    context_token_limit: int = 100000

class EmbeddingSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='EMBEDDING_')
    provider: Literal['openai', 'huggingface'] = 'openai'
    model: str = 'text-embedding-3-small'
    api_key: str | None = None
    dimension: int = 1536
    batch_size: int = 100

class SecuritySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='')
    secret_key: str = 'super-secret-key-change-me'
    jwt_secret_key: str = 'jwt-secret-key-change-me'
    jwt_algorithm: str = 'HS256'
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    allowed_hosts: str | list[str] = ['localhost', '127.0.0.1']
    cors_origins: str | list[str] = ['http://localhost:3000', 'http://localhost:5173', 'http://localhost:8000']
    max_upload_size_mb: int = 500
    ssrf_blocked_ranges: str | list[str] = ['10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '127.0.0.0/8', '169.254.0.0/16']

    @field_validator('allowed_hosts', 'cors_origins', 'ssrf_blocked_ranges', mode='after')
    @classmethod
    def parse_comma_separated_list(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            if v.startswith('[') and v.endswith(']'):
                import json
                try:
                    res = json.loads(v)
                    if isinstance(res, list):
                        return [str(x) for x in res]
                except Exception:
                    pass
            return [item.strip() for item in v.split(',') if item.strip()]
        return v if isinstance(v, list) else []

class OTELSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='OTEL_')
    endpoint: str = 'http://localhost:4317'
    service_name: str = 'repogenome-api'
    enabled: bool = True

class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='')
    workspace_root: str = '/tmp/repogenome-workspaces'
    max_workspace_size_gb: float = 10.0
    max_repo_size_mb: int = 2000
    shallow_clone_depth: int = 1
    max_concurrent_index_jobs: int = 10
    celery_worker_concurrency: int = 4

class RateLimitSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='RATE_LIMIT_')
    login: str = '10/minute'
    api: str = '200/minute'
    index: str = '5/hour'
    ai_query: str = '30/hour'

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore',
    )
    app_name: str = 'RepoGenome'
    app_env: Literal['development', 'staging', 'production'] = 'development'
    debug: bool = False
    log_level: str = 'INFO'
    log_format: Literal['json', 'console'] = 'json'

    database: DatabaseSettings = DatabaseSettings()
    redis: RedisSettings = RedisSettings()
    neo4j: Neo4jSettings = Neo4jSettings()
    github: GitHubSettings = GitHubSettings()
    llm: LLMSettings = LLMSettings()
    embedding: EmbeddingSettings = EmbeddingSettings()
    security: SecuritySettings = SecuritySettings()
    otel: OTELSettings = OTELSettings()
    workers: WorkerSettings = WorkerSettings()
    rate_limits: RateLimitSettings = RateLimitSettings()

    @model_validator(mode='before')
    @classmethod
    def load_env_urls(cls, values: Any) -> Any:
        if isinstance(values, dict):
            db_url = os.environ.get('DATABASE_URL')
            if db_url:
                db_settings = values.get('database', {})
                if isinstance(db_settings, dict):
                    db_settings['url'] = db_url
                    values['database'] = db_settings
            redis_url = os.environ.get('REDIS_URL')
            if redis_url:
                redis_settings = values.get('redis', {})
                if isinstance(redis_settings, dict):
                    redis_settings['url'] = redis_url
                    values['redis'] = redis_settings
        return values

    def validate_production_secrets(self) -> None:
        """Raise ConfigurationError if insecure default secrets are active in production."""
        if self.app_env != "production":
            return
        from app.core.exceptions import ConfigurationError

        insecure_defaults = {
            "secret_key": "super-secret-key-change-me",
            "jwt_secret_key": "jwt-secret-key-change-me",
        }
        weak = [
            field
            for field, default_val in insecure_defaults.items()
            if getattr(self.security, field, "") in ("", default_val)
            or len(str(getattr(self.security, field, ""))) < 32
        ]
        if weak:
            raise ConfigurationError(
                f"Insecure or weak (<32 chars) security settings in production: {', '.join(weak)}"
            )

settings = Settings()
