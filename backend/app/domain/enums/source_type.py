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
