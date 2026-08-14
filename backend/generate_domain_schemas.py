import os
import sys
from pathlib import Path

BASE_DIR = Path(r"c:\Users\mannu\OneDrive\Desktop\repoGenome\backend\app")

files = {
    # ---------------- ENUMS ----------------
    "domain/enums/__init__.py": """\
from .job_status import JobStatus, VALID_TRANSITIONS
from .symbol_type import SymbolType
from .risk_level import RiskLevel
from .finding_type import FindingType
from .query_type import QueryType
from .relationship_type import RelationshipType, RELATIONSHIP_WEIGHTS
from .source_type import SourceType, ResolutionStatus, JobTrigger, JobType, MemberRole, LanguageCode

__all__ = [
    "JobStatus", "VALID_TRANSITIONS",
    "SymbolType",
    "RiskLevel",
    "FindingType",
    "QueryType",
    "RelationshipType", "RELATIONSHIP_WEIGHTS",
    "SourceType", "ResolutionStatus", "JobTrigger", "JobType", "MemberRole", "LanguageCode"
]
""",
    "domain/enums/job_status.py": """\
from enum import StrEnum

class JobStatus(StrEnum):
    QUEUED = 'queued'
    CLONING = 'cloning'
    PARSING = 'parsing'
    ANALYZING = 'analyzing'
    BUILDING_GRAPH = 'building_graph'
    ANALYZING_RISKS = 'analyzing_risks'
    BUILDING_INDEX = 'building_index'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'

VALID_TRANSITIONS: dict[JobStatus, set[JobStatus]] = {
    JobStatus.QUEUED: {JobStatus.CLONING, JobStatus.CANCELLED},
    JobStatus.CLONING: {JobStatus.PARSING, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.PARSING: {JobStatus.ANALYZING, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.ANALYZING: {JobStatus.BUILDING_GRAPH, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.BUILDING_GRAPH: {JobStatus.ANALYZING_RISKS, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.ANALYZING_RISKS: {JobStatus.BUILDING_INDEX, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.BUILDING_INDEX: {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.COMPLETED: set(),
    JobStatus.FAILED: {JobStatus.QUEUED},
    JobStatus.CANCELLED: {JobStatus.QUEUED},
}
""",
    "domain/enums/symbol_type.py": """\
from enum import StrEnum

class SymbolType(StrEnum):
    FUNCTION = 'function'
    METHOD = 'method'
    CLASS = 'class'
    INTERFACE = 'interface'
    ENUM = 'enum'
    TYPE_ALIAS = 'type_alias'
    CONSTANT = 'constant'
    VARIABLE = 'variable'
    MODULE = 'module'
    PACKAGE = 'package'
    DECORATOR = 'decorator'
    ROUTE_HANDLER = 'route_handler'
    ORM_MODEL = 'orm_model'
    TEST_FUNCTION = 'test_function'
    TEST_CLASS = 'test_class'
""",
    "domain/enums/risk_level.py": """\
from enum import StrEnum

class RiskLevel(StrEnum):
    LOW = 'low'
    MEDIUM = 'medium'
    HIGH = 'high'
    CRITICAL = 'critical'
""",
    "domain/enums/finding_type.py": """\
from enum import StrEnum

class FindingType(StrEnum):
    CIRCULAR_DEPENDENCY = 'circular_dependency'
    GOD_CLASS = 'god_class'
    HIGH_FAN_OUT = 'high_fan_out'
    HIGH_FAN_IN = 'high_fan_in'
    DEAD_MODULE = 'dead_module'
    LAYER_VIOLATION = 'layer_violation'
    ARCHITECTURE_HOTSPOT = 'architecture_hotspot'
    LOW_TEST_COVERAGE = 'low_test_coverage'
    HIGH_COUPLING = 'high_coupling'
    UNSTABLE_MODULE = 'unstable_module'
    BUS_FACTOR_RISK = 'bus_factor_risk'
    EXCESSIVE_COMPLEXITY = 'excessive_complexity'
    ORPHANED_FILE = 'orphaned_file'
    DUPLICATE_DEPENDENCY = 'duplicate_dependency'
""",
    "domain/enums/query_type.py": """\
from enum import StrEnum

class QueryType(StrEnum):
    ARCHITECTURE = 'architecture'
    CODE = 'code'
    IMPACT = 'impact'
    DEPENDENCY = 'dependency'
    GIT = 'git'
    RISK = 'risk'
    DEBUGGING = 'debugging'
    GENERAL = 'general'
""",
    "domain/enums/relationship_type.py": """\
from enum import StrEnum

class RelationshipType(StrEnum):
    CALLS = 'CALLS'
    IMPORTS = 'IMPORTS'
    EXTENDS = 'EXTENDS'
    IMPLEMENTS = 'IMPLEMENTS'
    USES = 'USES'
    READS_FROM = 'READS_FROM'
    WRITES_TO = 'WRITES_TO'
    PUBLISHES = 'PUBLISHES'
    SUBSCRIBES_TO = 'SUBSCRIBES_TO'
    TESTS = 'TESTS'
    EXPOSES = 'EXPOSES'
    DEPENDS_ON = 'DEPENDS_ON'
    CONTAINS = 'CONTAINS'
    DECLARES = 'DECLARES'
    MODIFIED_IN = 'MODIFIED_IN'
    HANDLED_BY = 'HANDLED_BY'

RELATIONSHIP_WEIGHTS: dict[RelationshipType, float] = {
    RelationshipType.CALLS: 1.0,
    RelationshipType.IMPORTS: 0.7,
    RelationshipType.USES: 0.8,
    RelationshipType.PUBLISHES: 0.9,
    RelationshipType.SUBSCRIBES_TO: 0.9,
    RelationshipType.READS_FROM: 0.8,
    RelationshipType.WRITES_TO: 1.0,
    RelationshipType.TESTS: 0.6,
    RelationshipType.EXTENDS: 0.95,
    RelationshipType.IMPLEMENTS: 0.85,
    RelationshipType.DEPENDS_ON: 0.75,
    RelationshipType.EXPOSES: 0.8,
    RelationshipType.HANDLED_BY: 0.9,
    RelationshipType.CONTAINS: 0.5,
    RelationshipType.DECLARES: 0.6,
    RelationshipType.MODIFIED_IN: 0.3,
}
""",
    "domain/enums/source_type.py": """\
from enum import StrEnum

class SourceType(StrEnum):
    GITHUB = 'github'
    GITLAB = 'gitlab'
    BITBUCKET = 'bitbucket'
    ARCHIVE = 'archive'
    LOCAL = 'local'

class ResolutionStatus(StrEnum):
    RESOLVED = 'resolved'
    PARTIAL = 'partial'
    UNRESOLVED = 'unresolved'
    EXTERNAL = 'external'

class JobTrigger(StrEnum):
    MANUAL = 'manual'
    WEBHOOK = 'webhook'
    SCHEDULED = 'scheduled'

class JobType(StrEnum):
    FULL = 'full'
    INCREMENTAL = 'incremental'

class MemberRole(StrEnum):
    OWNER = 'owner'
    ADMIN = 'admin'
    MEMBER = 'member'
    VIEWER = 'viewer'

class LanguageCode(StrEnum):
    PYTHON = 'python'
    JAVASCRIPT = 'javascript'
    TYPESCRIPT = 'typescript'
    JAVA = 'java'
    GO = 'go'
    CPP = 'cpp'
    C = 'c'
    RUST = 'rust'
    KOTLIN = 'kotlin'
    RUBY = 'ruby'
    PHP = 'php'
    CSHARP = 'csharp'
    UNKNOWN = 'unknown'
""",
    # ---------------- INTERFACES ----------------
    "domain/interfaces/llm_provider.py": """\
from typing import Protocol, TypeVar, runtime_checkable
from dataclasses import dataclass

@dataclass
class Message:
    role: str  # 'system' | 'user' | 'assistant'
    content: str

@dataclass
class LLMResponse:
    content: str
    prompt_tokens: int
    completion_tokens: int
    model: str
    latency_ms: float
    finish_reason: str

T = TypeVar('T')

@runtime_checkable
class LLMProvider(Protocol):
    async def generate(self, messages: list[Message], *, max_tokens: int = 4096, temperature: float = 0.1) -> LLMResponse: ...
    async def structured_generate(self, messages: list[Message], schema: type[T], *, max_tokens: int = 4096) -> T: ...
    def count_tokens(self, text: str) -> int: ...
    @property
    def model_name(self) -> str: ...
    @property
    def provider_name(self) -> str: ...
""",
    "domain/interfaces/embedding_provider.py": """\
from typing import Protocol, runtime_checkable

@runtime_checkable
class EmbeddingProvider(Protocol):
    async def embed(self, text: str) -> list[float]: ...
    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...
    @property
    def dimension(self) -> int: ...
    @property
    def model_name(self) -> str: ...
""",
    "domain/interfaces/graph_store.py": """\
from typing import Protocol, Any, runtime_checkable

@runtime_checkable
class GraphStore(Protocol):
    async def execute_query(self, query: str, parameters: dict[str, Any] | None = None) -> list[dict[str, Any]]: ...
    async def close(self) -> None: ...
""",
    "domain/interfaces/cache_store.py": """\
from typing import Protocol, Any, runtime_checkable

@runtime_checkable
class CacheStore(Protocol):
    async def get(self, key: str) -> Any: ...
    async def set(self, key: str, value: Any, expire: int | None = None) -> None: ...
    async def delete(self, key: str) -> None: ...
""",
    # ---------------- INFRASTRUCTURE BASE ----------------
    "infrastructure/postgres/base.py": """\
import uuid
from datetime import datetime
from sqlalchemy import UUID, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class UUIDMixin:
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
""",
    # ---------------- MODELS ----------------
    "domain/models/user.py": """\
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'users'
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    github_id: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    github_username: Mapped[str | None] = mapped_column(String(100))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    
    memberships: Mapped[list["Membership"]] = relationship(back_populates='user', cascade='all, delete-orphan')
    api_keys: Mapped[list["ApiKey"]] = relationship(back_populates='user', cascade='all, delete-orphan')
""",
    "domain/models/organization.py": """\
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class Organization(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'organizations'
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    
    memberships: Mapped[list["Membership"]] = relationship(back_populates='organization', cascade='all, delete-orphan')
    projects: Mapped[list["Project"]] = relationship(back_populates='organization', cascade='all, delete-orphan')
""",
    "domain/models/membership.py": """\
import uuid
from sqlalchemy import ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import MemberRole

class Membership(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'memberships'
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False)
    role: Mapped[MemberRole] = mapped_column(SQLEnum(MemberRole, name='member_role_enum'), nullable=False)
    
    user: Mapped["User"] = relationship(back_populates='memberships')
    organization: Mapped["Organization"] = relationship(back_populates='memberships')
""",
    "domain/models/api_key.py": """\
import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class ApiKey(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'api_keys'
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    
    user: Mapped["User"] = relationship(back_populates='api_keys')
""",
    "domain/models/project.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class Project(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'projects'
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000))
    
    organization: Mapped["Organization"] = relationship(back_populates='projects')
    repositories: Mapped[list["Repository"]] = relationship(back_populates='project', cascade='all, delete-orphan')
""",
    "domain/models/repository.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class Repository(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repositories'
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    
    project: Mapped["Project"] = relationship(back_populates='repositories')
    sources: Mapped[list["RepositorySource"]] = relationship(back_populates='repository', cascade='all, delete-orphan')
    index_jobs: Mapped[list["IndexJob"]] = relationship(back_populates='repository', cascade='all, delete-orphan')
""",
    "domain/models/repository_source.py": """\
import uuid
from sqlalchemy import String, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import SourceType

class RepositorySource(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repository_sources'
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(SQLEnum(SourceType, name='source_type_enum'), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    
    repository: Mapped["Repository"] = relationship(back_populates='sources')
    branches: Mapped[list["RepositoryBranch"]] = relationship(back_populates='source', cascade='all, delete-orphan')
""",
    "domain/models/repository_branch.py": """\
import uuid
from sqlalchemy import String, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class RepositoryBranch(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repository_branches'
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_sources.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    source: Mapped["RepositorySource"] = relationship(back_populates='branches')
    versions: Mapped[list["RepositoryVersion"]] = relationship(back_populates='branch', cascade='all, delete-orphan')
""",
    "domain/models/repository_version.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class RepositoryVersion(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repository_versions'
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_branches.id', ondelete='CASCADE'), nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    
    branch: Mapped["RepositoryBranch"] = relationship(back_populates='versions')
""",
    "domain/models/index_job.py": """\
import uuid
from datetime import datetime
from sqlalchemy import String, Integer, ForeignKey, Enum as SQLEnum, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import JobType, JobStatus, JobTrigger

class IndexJob(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'index_jobs'
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False)
    job_type: Mapped[JobType] = mapped_column(SQLEnum(JobType, name='job_type_enum'), nullable=False)
    status: Mapped[JobStatus] = mapped_column(SQLEnum(JobStatus, name='job_status_enum'), nullable=False)
    trigger: Mapped[JobTrigger] = mapped_column(SQLEnum(JobTrigger, name='job_trigger_enum'), nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    base_commit_sha: Mapped[str | None] = mapped_column(String(40))
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_stage: Mapped[str | None] = mapped_column(String(255))
    files_total: Mapped[int] = mapped_column(Integer, default=0)
    files_processed: Mapped[int] = mapped_column(Integer, default=0)
    symbols_extracted: Mapped[int] = mapped_column(Integer, default=0)
    graph_nodes_created: Mapped[int] = mapped_column(Integer, default=0)
    graph_edges_created: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(String(1000))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    celery_task_id: Mapped[str | None] = mapped_column(String(255))
    
    repository: Mapped["Repository"] = relationship(back_populates='index_jobs')
    stages: Mapped[list["IndexStage"]] = relationship(back_populates='job', cascade='all, delete-orphan')
""",
    "domain/models/index_stage.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class IndexStage(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'index_stages'
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('index_jobs.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(100), nullable=False)
    
    job: Mapped["IndexJob"] = relationship(back_populates='stages')
""",
    "domain/models/file_record.py": """\
import uuid
from sqlalchemy import String, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class FileRecord(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'file_records'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    path: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
""",
    "domain/models/symbol.py": """\
import uuid
from sqlalchemy import String, Integer, ForeignKey, Enum as SQLEnum, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import SymbolType, LanguageCode

class Symbol(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'symbols'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('file_records.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    qualified_name: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    symbol_type: Mapped[SymbolType] = mapped_column(SQLEnum(SymbolType, name='symbol_type_enum'), nullable=False)
    language: Mapped[LanguageCode] = mapped_column(SQLEnum(LanguageCode, name='language_code_enum'), nullable=False)
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)
    start_column: Mapped[int] = mapped_column(Integer, nullable=False)
    end_column: Mapped[int] = mapped_column(Integer, nullable=False)
    visibility: Mapped[str | None] = mapped_column(String(50))
    signature: Mapped[str | None] = mapped_column(String(2048))
    complexity: Mapped[int | None] = mapped_column(Integer)
    is_test: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_: Mapped[dict | None] = mapped_column('metadata', JSONB)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
""",
    "domain/models/dependency.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class Dependency(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'dependencies'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    source_symbol_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('symbols.id', ondelete='CASCADE'), nullable=False)
    target_symbol_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('symbols.id', ondelete='CASCADE'), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(100), nullable=False)
""",
    "domain/models/api_endpoint.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class ApiEndpoint(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'api_endpoints'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    path: Mapped[str] = mapped_column(String(1024), nullable=False)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    handler_symbol_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('symbols.id', ondelete='SET NULL'))
""",
    "domain/models/database_entity.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class DatabaseEntity(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'database_entities'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    symbol_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('symbols.id', ondelete='SET NULL'))
""",
    "domain/models/event_channel.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class EventChannel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'event_channels'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
""",
    "domain/models/risk_finding.py": """\
import uuid
from sqlalchemy import String, Float, ForeignKey, Enum as SQLEnum, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import FindingType, RiskLevel

class RiskFinding(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'risk_findings'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    finding_type: Mapped[FindingType] = mapped_column(SQLEnum(FindingType, name='finding_type_enum'), nullable=False)
    severity: Mapped[RiskLevel] = mapped_column(SQLEnum(RiskLevel, name='risk_level_enum'), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    target_type: Mapped[str] = mapped_column(String(100), nullable=False)
    target_id: Mapped[str] = mapped_column(String(255), nullable=False)
    target_name: Mapped[str] = mapped_column(String(1024), nullable=False)
    description: Mapped[str] = mapped_column(String(2048), nullable=False)
    explanation: Mapped[str] = mapped_column(String, nullable=False)
    evidence: Mapped[dict | None] = mapped_column(JSONB)
    recommendations: Mapped[dict | None] = mapped_column(JSONB)
    graph_node_id: Mapped[str | None] = mapped_column(String(255))
    auto_detected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
""",
    "domain/models/impact_analysis.py": """\
import uuid
from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class ImpactAnalysis(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'impact_analyses'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    results: Mapped[dict] = mapped_column(JSONB, nullable=False)
""",
    "domain/models/chat_session.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class ChatSession(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'chat_sessions'
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    
    messages: Mapped[list["ChatMessage"]] = relationship(back_populates='session', cascade='all, delete-orphan')
""",
    "domain/models/chat_message.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class ChatMessage(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'chat_messages'
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('chat_sessions.id', ondelete='CASCADE'), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    content: Mapped[str] = mapped_column(String, nullable=False)
    
    session: Mapped["ChatSession"] = relationship(back_populates='messages')
""",
    "domain/models/query_record.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class QueryRecord(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'query_records'
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    query_text: Mapped[str] = mapped_column(String, nullable=False)
""",
    "domain/models/embedding_reference.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class EmbeddingReference(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'embedding_references'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    reference_type: Mapped[str] = mapped_column(String(100), nullable=False)
    reference_id: Mapped[str] = mapped_column(String(255), nullable=False)
""",
    "domain/models/audit_event.py": """\
import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime, func, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base

class AuditEvent(Base):
    __tablename__ = 'audit_events'
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'))
    organization_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('organizations.id', ondelete='SET NULL'))
    action: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    resource_type: Mapped[str | None] = mapped_column(String(100))
    resource_id: Mapped[str | None] = mapped_column(String(255))
    metadata_: Mapped[dict | None] = mapped_column('metadata', JSONB)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(1024))
    request_id: Mapped[str | None] = mapped_column(String(255))
    result: Mapped[str] = mapped_column(String(50), nullable=False) # 'success' or 'failure'
    
    __table_args__ = (
        Index('ix_audit_events_org_created_desc', 'organization_id', 'created_at', postgresql_ops={'created_at': 'DESC'}),
    )
""",
    "domain/models/webhook.py": """\
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class Webhook(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'webhooks'
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    secret: Mapped[str | None] = mapped_column(String(255))
""",
    "domain/models/__init__.py": """\
from .user import User
from .organization import Organization
from .membership import Membership
from .api_key import ApiKey
from .project import Project
from .repository import Repository
from .repository_source import RepositorySource
from .repository_branch import RepositoryBranch
from .repository_version import RepositoryVersion
from .index_job import IndexJob
from .index_stage import IndexStage
from .file_record import FileRecord
from .symbol import Symbol
from .dependency import Dependency
from .api_endpoint import ApiEndpoint
from .database_entity import DatabaseEntity
from .event_channel import EventChannel
from .risk_finding import RiskFinding
from .impact_analysis import ImpactAnalysis
from .chat_session import ChatSession
from .chat_message import ChatMessage
from .query_record import QueryRecord
from .embedding_reference import EmbeddingReference
from .audit_event import AuditEvent
from .webhook import Webhook

__all__ = [
    "User", "Organization", "Membership", "ApiKey", "Project", "Repository", 
    "RepositorySource", "RepositoryBranch", "RepositoryVersion", "IndexJob", 
    "IndexStage", "FileRecord", "Symbol", "Dependency", "ApiEndpoint", 
    "DatabaseEntity", "EventChannel", "RiskFinding", "ImpactAnalysis", 
    "ChatSession", "ChatMessage", "QueryRecord", "EmbeddingReference", 
    "AuditEvent", "Webhook"
]
""",
    # ---------------- SCHEMAS ----------------
    "schemas/common.py": """\
from pydantic import BaseModel, ConfigDict
from typing import Any

class PaginatedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    items: list[Any]
    total: int
    page: int
    page_size: int
    has_next: bool

class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str
    detail: str | None = None

class ErrorResponse(BaseModel):
    error: ErrorDetail
""",
    "schemas/auth.py": """\
from pydantic import BaseModel, ConfigDict, EmailStr
from datetime import datetime
import uuid

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str | None = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int

class RefreshRequest(BaseModel):
    refresh_token: str

class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    full_name: str | None
    is_active: bool
    is_superuser: bool
    github_username: str | None
    created_at: datetime
    updated_at: datetime
""",
    "schemas/user.py": """\
from pydantic import BaseModel, ConfigDict, EmailStr
from datetime import datetime
import uuid

class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    full_name: str | None
    is_active: bool
    is_superuser: bool
    github_username: str | None
    created_at: datetime
    updated_at: datetime

class UserUpdateRequest(BaseModel):
    full_name: str | None = None
    password: str | None = None

class ApiKeyCreateRequest(BaseModel):
    name: str

class ApiKeyCreateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    key: str  # Only returned once on creation
    expires_at: datetime | None
    created_at: datetime

class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime
""",
    "schemas/organization.py": """\
from pydantic import BaseModel, ConfigDict
from datetime import datetime
import uuid
from app.domain.enums import MemberRole

class OrganizationCreate(BaseModel):
    name: str
    slug: str

class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    slug: str
    created_at: datetime
    updated_at: datetime

class MemberInvite(BaseModel):
    email: str
    role: MemberRole

class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    organization_id: uuid.UUID
    role: MemberRole
    created_at: datetime
""",
    "schemas/repository.py": """\
from pydantic import BaseModel, ConfigDict, HttpUrl
from datetime import datetime
import uuid
from app.domain.enums import SourceType

class RepositoryCreate(BaseModel):
    name: str
    project_id: uuid.UUID
    source_type: SourceType
    source_url: HttpUrl

class RepositoryStats(BaseModel):
    files: int
    symbols: int
    apis: int
    risks: int

class RepositoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    created_at: datetime
    updated_at: datetime
    stats: RepositoryStats | None = None
""",
    "schemas/job.py": """\
from pydantic import BaseModel, ConfigDict
from datetime import datetime
import uuid
from app.domain.enums import JobType, JobStatus, JobTrigger

class IndexJobCreate(BaseModel):
    repository_id: uuid.UUID
    job_type: JobType
    trigger: JobTrigger = JobTrigger.MANUAL
    commit_sha: str | None = None

class IndexJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    repository_id: uuid.UUID
    job_type: JobType
    status: JobStatus
    trigger: JobTrigger
    commit_sha: str | None
    base_commit_sha: str | None
    progress: int
    current_stage: str | None
    files_total: int
    files_processed: int
    symbols_extracted: int
    graph_nodes_created: int
    graph_edges_created: int
    error_code: str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    retry_count: int
    created_at: datetime
    updated_at: datetime

class IndexJobProgress(BaseModel):
    job_id: uuid.UUID
    status: JobStatus
    progress: int
    current_stage: str | None
""",
    "schemas/symbol.py": """\
from pydantic import BaseModel, ConfigDict
from typing import Any
import uuid
from app.domain.enums import SymbolType, LanguageCode

class SymbolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    repository_version_id: uuid.UUID
    file_id: uuid.UUID
    name: str
    qualified_name: str
    symbol_type: SymbolType
    language: LanguageCode
    start_line: int
    end_line: int
    start_column: int
    end_column: int
    visibility: str | None
    signature: str | None
    complexity: int | None
    is_test: bool
    metadata_: dict[str, Any] | None

class SymbolSearchRequest(BaseModel):
    query: str
    repository_version_id: uuid.UUID | None = None
    symbol_type: SymbolType | None = None
    language: LanguageCode | None = None
    limit: int = 50
    offset: int = 0
""",
    "schemas/dependency.py": """\
from pydantic import BaseModel, ConfigDict
import uuid

class DependencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    source_symbol_id: uuid.UUID
    target_symbol_id: uuid.UUID
    relationship_type: str

class DependencyQueryParams(BaseModel):
    repository_version_id: uuid.UUID
    symbol_id: uuid.UUID | None = None
    relationship_type: str | None = None
    limit: int = 50
""",
    "schemas/impact.py": """\
from pydantic import BaseModel, ConfigDict
from typing import Any
import uuid

class ImpactAnalysisRequest(BaseModel):
    target_type: str
    target_id: str
    max_depth: int = 5

class ImpactAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    score: float
    confidence: float
    affected_components: list[dict[str, Any]]
    affected_apis: list[dict[str, Any]]
    affected_tests: list[dict[str, Any]]
    graph_paths: list[dict[str, Any]]
    risk_factors: list[dict[str, Any]]
""",
    "schemas/risk.py": """\
from pydantic import BaseModel, ConfigDict
from typing import Any
import uuid
from app.domain.enums import FindingType, RiskLevel

class RiskFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    repository_version_id: uuid.UUID
    finding_type: FindingType
    severity: RiskLevel
    score: float
    target_type: str
    target_id: str
    target_name: str
    description: str
    explanation: str
    evidence: dict[str, Any] | None
    recommendations: dict[str, Any] | None
    graph_node_id: str | None
    auto_detected: bool

class RiskSummary(BaseModel):
    total_findings: int
    critical: int
    high: int
    medium: int
    low: int
    top_findings: list[RiskFindingResponse]
""",
    "schemas/query.py": """\
from pydantic import BaseModel, ConfigDict
from typing import Any
import uuid
from app.domain.enums import QueryType

class QueryRequest(BaseModel):
    question: str
    session_id: uuid.UUID | None = None
    query_type: QueryType = QueryType.GENERAL

class QueryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    answer: str
    confidence: float
    sources: list[dict[str, Any]]
    graph_paths: list[dict[str, Any]]
    uncertainties: list[str]
    token_usage: dict[str, int]
"""
}

def main():
    for rel_path, content in files.items():
        full_path = BASE_DIR / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Created: {full_path}")

if __name__ == "__main__":
    main()
