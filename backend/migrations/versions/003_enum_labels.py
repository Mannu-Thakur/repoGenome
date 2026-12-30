"""Align PostgreSQL enum labels with the ORM.

Revision ID: 003_enum_labels
Revises: 002_chat_session_repository_id
"""
from alembic import op

revision = "003_enum_labels"
down_revision = "002_chat_session_repository_id"
branch_labels = None
depends_on = None

LABELS = {'member_role_enum': ['owner', 'admin', 'member', 'viewer'], 'source_type_enum': ['github', 'gitlab', 'bitbucket', 'archive', 'local'], 'job_type_enum': ['full', 'incremental'], 'job_status_enum': ['queued', 'cloning', 'parsing', 'analyzing', 'building_graph', 'analyzing_risks', 'building_index', 'completed', 'failed', 'cancelled'], 'job_trigger_enum': ['manual', 'webhook', 'scheduled'], 'language_code_enum': ['python', 'javascript', 'typescript', 'java', 'go', 'cpp', 'c', 'rust', 'kotlin', 'ruby', 'php', 'csharp', 'unknown'], 'symbol_type_enum': ['module', 'class', 'interface', 'struct', 'enum', 'function', 'method', 'constructor', 'property', 'variable', 'constant', 'type_alias', 'namespace', 'package', 'route_handler', 'controller', 'service', 'repository', 'model', 'entity', 'table', 'event', 'topic', 'queue', 'consumer', 'producer'], 'finding_type_enum': ['circular_dependency', 'god_class', 'high_fan_out', 'high_fan_in', 'dead_module', 'layer_violation', 'architecture_hotspot', 'low_test_coverage', 'high_coupling', 'unstable_module', 'bus_factor_risk', 'excessive_complexity', 'orphaned_file', 'duplicate_dependency'], 'risk_level_enum': ['low', 'medium', 'high', 'critical']}

NEW_SYMBOLS = ("TEST_FUNCTION", "TEST_CLASS", "DECORATOR", "ORM_MODEL")


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for name, labels in LABELS.items():
        for label in labels:
            op.execute(f"ALTER TYPE {name} RENAME VALUE '{label}' TO '{label.upper()}'")
    for label in NEW_SYMBOLS:
        op.execute(f"ALTER TYPE symbol_type_enum ADD VALUE IF NOT EXISTS '{label}'")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    # PostgreSQL cannot remove enum values in place. Refuse a lossy downgrade.
    raise RuntimeError("Restore a pre-upgrade backup to roll back enum-label migration")
