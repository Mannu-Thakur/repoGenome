class RepoGenomeError(Exception):
    def __init__(self, message: str, code: str = 'INTERNAL_ERROR', status_code: int = 500, detail: str | None = None):
        self.code = code
        self.message = f"{message}: {detail}" if detail else message
        self.status_code = status_code
        super().__init__(self.message)

class NotFoundError(RepoGenomeError):
    def __init__(self, message: str = 'Not found', detail: str | None = None):
        super().__init__(message, code='NOT_FOUND', status_code=404, detail=detail)

class RepositoryNotFoundError(NotFoundError):
    def __init__(self, detail: str | None = None):
        super().__init__('Repository not found', detail)

class IndexJobNotFoundError(NotFoundError):
    def __init__(self, detail: str | None = None):
        super().__init__('Index job not found', detail)

class SymbolNotFoundError(NotFoundError):
    def __init__(self, detail: str | None = None):
        super().__init__('Symbol not found', detail)

class OrganizationNotFoundError(NotFoundError):
    def __init__(self, detail: str | None = None):
        super().__init__('Organization not found', detail)

class UserNotFoundError(NotFoundError):
    def __init__(self, detail: str | None = None):
        super().__init__('User not found', detail)

class ProjectNotFoundError(NotFoundError):
    def __init__(self, detail: str | None = None):
        super().__init__('Project not found', detail)

class AuthenticationError(RepoGenomeError):
    def __init__(self, message: str = 'Authentication failed', detail: str | None = None):
        super().__init__(message, code='UNAUTHENTICATED', status_code=401, detail=detail)

class AuthorizationError(RepoGenomeError):
    def __init__(self, message: str = 'Forbidden', detail: str | None = None):
        super().__init__(message, code='FORBIDDEN', status_code=403, detail=detail)

class InsufficientPermissionsError(AuthorizationError):
    def __init__(self, detail: str | None = None):
        super().__init__('Insufficient permissions', detail)

class RepositoryAccessDeniedError(AuthorizationError):
    def __init__(self, detail: str | None = None):
        super().__init__('Repository access denied', detail)

class ValidationError(RepoGenomeError):
    def __init__(self, message: str = 'Validation error', detail: str | None = None):
        super().__init__(message, code='VALIDATION_ERROR', status_code=422, detail=detail)

class InvalidRepositoryUrlError(ValidationError):
    def __init__(self, detail: str | None = None):
        super().__init__('Invalid repository URL', detail)

class UnsupportedLanguageError(ValidationError):
    def __init__(self, detail: str | None = None):
        super().__init__('Unsupported language', detail)

class ConflictError(RepoGenomeError):
    def __init__(self, message: str = 'Resource conflict', detail: str | None = None):
        super().__init__(message, code='CONFLICT', status_code=409, detail=detail)

class RepositoryAlreadyExistsError(ConflictError):
    def __init__(self, detail: str | None = None):
        super().__init__('Repository already exists', detail)

class UserAlreadyExistsError(ConflictError):
    def __init__(self, detail: str | None = None):
        super().__init__('User already exists', detail)

class JobAlreadyRunningError(ConflictError):
    def __init__(self, detail: str | None = None):
        super().__init__('Job is already running', detail)

class RateLimitExceededError(RepoGenomeError):
    def __init__(self, message: str = 'Too many requests', retry_after: int = 60, detail: str | None = None):
        super().__init__(message, code='RATE_LIMIT_EXCEEDED', status_code=429, detail=detail)
        self.retry_after = retry_after

class ExternalServiceError(RepoGenomeError):
    def __init__(self, message: str = 'External service error', detail: str | None = None):
        super().__init__(message, code='BAD_GATEWAY', status_code=502, detail=detail)

class GitHubAPIError(ExternalServiceError):
    def __init__(self, github_status: int, detail: str | None = None):
        super().__init__('GitHub API error', detail)
        self.github_status = github_status

class LLMProviderError(ExternalServiceError):
    def __init__(self, provider: str, detail: str | None = None):
        super().__init__('LLM Provider error', detail)
        self.provider = provider

class GraphSyncError(ExternalServiceError):
    def __init__(self, detail: str | None = None):
        super().__init__('Graph synchronization error', detail)

class AnalysisError(RepoGenomeError):
    def __init__(self, message: str = 'Analysis error', detail: str | None = None):
        super().__init__(message, code='ANALYSIS_ERROR', status_code=500, detail=detail)

class ParsingError(AnalysisError):
    def __init__(self, file_path: str, language: str, detail: str | None = None):
        super().__init__('Parsing error', detail)
        self.file_path = file_path
        self.language = language

class ImpactAnalysisError(AnalysisError):
    def __init__(self, detail: str | None = None):
        super().__init__('Impact analysis error', detail)

class RiskCalculationError(AnalysisError):
    def __init__(self, detail: str | None = None):
        super().__init__('Risk calculation error', detail)

class ArchiveSecurityError(RepoGenomeError):
    def __init__(self, detail: str | None = None):
        super().__init__('Archive security error', code='ARCHIVE_SECURITY_ERROR', status_code=400, detail=detail)

class SSRFProtectionError(RepoGenomeError):
    def __init__(self, detail: str | None = None):
        super().__init__('SSRF protection error', code='SSRF_PROTECTION_ERROR', status_code=400, detail=detail)

NotFoundException = NotFoundError
ValidationException = ValidationError
ConfigurationError = RepoGenomeError

