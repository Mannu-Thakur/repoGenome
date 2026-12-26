"""Initial schema aligned with app.domain.models

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-08-13 20:10:32.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "vector"')

    # users
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('email', sa.String(255), nullable=False, unique=True),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(255), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_superuser', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('github_id', sa.String(100), nullable=True, unique=True),
        sa.Column('github_username', sa.String(100), nullable=True),
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)
    op.create_index('ix_users_github_id', 'users', ['github_id'], unique=True)
    op.execute('CREATE INDEX ix_users_email_trgm ON users USING gin (email gin_trgm_ops)')

    # organizations
    op.create_table(
        'organizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('slug', sa.String(255), nullable=False, unique=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_organizations_slug', 'organizations', ['slug'], unique=True)

    # memberships
    member_role_enum = sa.Enum('owner', 'admin', 'member', 'viewer', name='member_role_enum')
    op.create_table(
        'memberships',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', member_role_enum, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('user_id', 'organization_id', name='uq_membership_user_org'),
    )

    # api_keys
    op.create_table(
        'api_keys',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('key_hash', sa.String(255), nullable=False, unique=True),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_api_keys_key_hash', 'api_keys', ['key_hash'], unique=True)

    # projects
    op.create_table(
        'projects',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.String(1000), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # repositories (project_id nullable to support standalone/default repos)
    op.create_table(
        'repositories',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # repository_sources
    source_type_enum = sa.Enum('github', 'gitlab', 'bitbucket', 'archive', 'local', name='source_type_enum')
    op.create_table(
        'repository_sources',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_type', source_type_enum, nullable=False),
        sa.Column('source_url', sa.String(1024), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # repository_branches
    op.create_table(
        'repository_branches',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('source_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_sources.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('is_default', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('source_id', 'name', name='uq_branch_source_name'),
    )

    # repository_versions
    op.create_table(
        'repository_versions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=True),
        sa.Column('branch_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_branches.id', ondelete='CASCADE'), nullable=True),
        sa.Column('commit_sha', sa.String(40), nullable=False, server_default='head'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_repository_versions_commit_sha', 'repository_versions', ['commit_sha'])

    # index_jobs
    job_type_enum = sa.Enum('full', 'incremental', name='job_type_enum')
    job_status_enum = sa.Enum(
        'queued', 'cloning', 'parsing', 'analyzing', 'building_graph',
        'analyzing_risks', 'building_index', 'completed', 'failed', 'cancelled',
        name='job_status_enum',
    )
    job_trigger_enum = sa.Enum('manual', 'webhook', 'scheduled', name='job_trigger_enum')
    op.create_table(
        'index_jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('job_type', job_type_enum, nullable=False),
        sa.Column('status', job_status_enum, nullable=False),
        sa.Column('trigger', job_trigger_enum, nullable=False),
        sa.Column('commit_sha', sa.String(40), nullable=True),
        sa.Column('base_commit_sha', sa.String(40), nullable=True),
        sa.Column('progress', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('current_stage', sa.String(255), nullable=True),
        sa.Column('files_total', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('files_processed', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('symbols_extracted', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('graph_nodes_created', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('graph_edges_created', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_code', sa.String(100), nullable=True),
        sa.Column('error_message', sa.String(1000), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('celery_task_id', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_index_jobs_repo_status', 'index_jobs', ['repository_id', 'status'])

    # index_stages
    op.create_table(
        'index_stages',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('job_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('index_jobs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('status', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # file_records
    language_code_enum = sa.Enum(
        'python', 'javascript', 'typescript', 'java', 'go', 'cpp', 'c',
        'rust', 'kotlin', 'ruby', 'php', 'csharp', 'unknown',
        name='language_code_enum',
    )
    op.create_table(
        'file_records',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('path', sa.String(1024), nullable=False),
        sa.Column('language', language_code_enum, nullable=True),
        sa.Column('lines', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('content_hash', sa.String(64), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_file_records_path', 'file_records', ['path'])
    op.create_index('ix_file_records_language', 'file_records', ['language'])

    # symbols
    symbol_type_enum = sa.Enum(
        'module', 'class', 'interface', 'struct', 'enum', 'function', 'method',
        'constructor', 'property', 'variable', 'constant', 'type_alias', 'namespace',
        'package', 'route_handler', 'controller', 'service', 'repository', 'model',
        'entity', 'table', 'event', 'topic', 'queue', 'consumer', 'producer',
        name='symbol_type_enum',
    )
    op.create_table(
        'symbols',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('file_records.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('qualified_name', sa.String(1024), nullable=False),
        sa.Column('symbol_type', symbol_type_enum, nullable=False),
        sa.Column('language', language_code_enum, nullable=False),
        sa.Column('start_line', sa.Integer(), nullable=False),
        sa.Column('end_line', sa.Integer(), nullable=False),
        sa.Column('start_column', sa.Integer(), nullable=False),
        sa.Column('end_column', sa.Integer(), nullable=False),
        sa.Column('visibility', sa.String(50), nullable=True),
        sa.Column('signature', sa.String(2048), nullable=True),
        sa.Column('complexity', sa.Integer(), nullable=True),
        sa.Column('is_test', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('metadata', sa.JSON(), nullable=True),
        sa.Column('content_hash', sa.String(64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_symbols_repository_version_id', 'symbols', ['repository_version_id'])
    op.create_index('ix_symbols_file_id', 'symbols', ['file_id'])
    op.create_index('ix_symbols_qualified_name', 'symbols', ['qualified_name'])

    # dependencies
    op.create_table(
        'dependencies',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_symbol_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('symbols.id', ondelete='CASCADE'), nullable=False),
        sa.Column('target_symbol_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('symbols.id', ondelete='CASCADE'), nullable=False),
        sa.Column('relationship_type', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_dependencies_repository_version_id', 'dependencies', ['repository_version_id'])
    op.create_index('ix_dependencies_source_symbol_id', 'dependencies', ['source_symbol_id'])
    op.create_index('ix_dependencies_target_symbol_id', 'dependencies', ['target_symbol_id'])

    # api_endpoints
    op.create_table(
        'api_endpoints',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('path', sa.String(1024), nullable=False),
        sa.Column('method', sa.String(20), nullable=False),
        sa.Column('handler_symbol_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('symbols.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # database_entities
    op.create_table(
        'database_entities',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('symbol_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('symbols.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # event_channels
    op.create_table(
        'event_channels',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # risk_findings
    finding_type_enum = sa.Enum(
        'circular_dependency', 'god_class', 'high_fan_out', 'high_fan_in', 'dead_module',
        'layer_violation', 'architecture_hotspot', 'low_test_coverage', 'high_coupling',
        'unstable_module', 'bus_factor_risk', 'excessive_complexity', 'orphaned_file',
        'duplicate_dependency',
        name='finding_type_enum',
    )
    risk_level_enum = sa.Enum('low', 'medium', 'high', 'critical', name='risk_level_enum')
    op.create_table(
        'risk_findings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('finding_type', finding_type_enum, nullable=False),
        sa.Column('severity', risk_level_enum, nullable=False),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('target_type', sa.String(100), nullable=False),
        sa.Column('target_id', sa.String(255), nullable=False),
        sa.Column('target_name', sa.String(1024), nullable=False),
        sa.Column('description', sa.String(2048), nullable=False),
        sa.Column('explanation', sa.String(), nullable=False),
        sa.Column('evidence', sa.JSON(), nullable=True),
        sa.Column('recommendations', sa.JSON(), nullable=True),
        sa.Column('graph_node_id', sa.String(255), nullable=True),
        sa.Column('auto_detected', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_risk_findings_version_severity', 'risk_findings', ['repository_version_id', 'severity'])

    # impact_analyses
    op.create_table(
        'impact_analyses',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('results', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # chat_sessions
    op.create_table(
        'chat_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # chat_messages
    op.create_table(
        'chat_messages',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('chat_sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', sa.String(50), nullable=False),
        sa.Column('content', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # query_records
    op.create_table(
        'query_records',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('query_text', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # document_chunks (pgvector storage)
    op.create_table(
        'document_chunks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=True),
        sa.Column('file_path', sa.String(1024), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.execute('ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS embedding vector(1536)')

    # embedding_references
    op.create_table(
        'embedding_references',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reference_type', sa.String(100), nullable=False),
        sa.Column('reference_id', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # audit_events
    op.create_table(
        'audit_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='SET NULL'), nullable=True),
        sa.Column('action', sa.String(255), nullable=False),
        sa.Column('resource_type', sa.String(100), nullable=True),
        sa.Column('resource_id', sa.String(255), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=True),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('user_agent', sa.String(1024), nullable=True),
        sa.Column('request_id', sa.String(255), nullable=True),
        sa.Column('result', sa.String(50), nullable=False),
    )
    op.create_index('ix_audit_events_action', 'audit_events', ['action'])
    op.create_index('ix_audit_events_org_created_desc', 'audit_events', ['organization_id', 'created_at'])

    # webhooks
    op.create_table(
        'webhooks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('url', sa.String(1024), nullable=False),
        sa.Column('secret', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('webhooks')
    op.drop_table('audit_events')
    op.drop_table('embedding_references')
    op.drop_table('document_chunks')
    op.drop_table('query_records')
    op.drop_table('chat_messages')
    op.drop_table('chat_sessions')
    op.drop_table('impact_analyses')
    op.drop_table('risk_findings')
    op.drop_table('event_channels')
    op.drop_table('database_entities')
    op.drop_table('api_endpoints')
    op.drop_table('dependencies')
    op.drop_table('symbols')
    op.drop_table('file_records')
    op.drop_table('index_stages')
    op.drop_table('index_jobs')
    op.drop_table('repository_versions')
    op.drop_table('repository_branches')
    op.drop_table('repository_sources')
    op.drop_table('repositories')
    op.drop_table('projects')
    op.drop_table('api_keys')
    op.drop_table('memberships')
    op.drop_table('organizations')
    op.drop_table('users')

    for enum_name in (
        'risk_level_enum', 'finding_type_enum', 'symbol_type_enum',
        'language_code_enum', 'job_trigger_enum', 'job_status_enum',
        'job_type_enum', 'source_type_enum', 'member_role_enum',
    ):
        op.execute(f'DROP TYPE IF EXISTS {enum_name}')

    op.execute('DROP EXTENSION IF EXISTS "vector"')
    op.execute('DROP EXTENSION IF EXISTS "pg_trgm"')
    op.execute('DROP EXTENSION IF EXISTS "uuid-ossp"')
