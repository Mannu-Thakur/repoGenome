"""Add dedicated repository_id column to chat_sessions

Revision ID: 002_chat_session_repository_id
Revises: 001_initial_schema
Create Date: 2026-12-26 11:40:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '002_chat_session_repository_id'
down_revision = '001_initial_schema'
branch_labels = None
depends_on = None

_LEGACY_PREFIX = 'repogenome_repo_id:'


def upgrade() -> None:
    op.add_column(
        'chat_sessions',
        sa.Column(
            'repository_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('repositories.id', ondelete='CASCADE'),
            nullable=True,
        ),
    )
    op.create_index(
        'ix_chat_sessions_repository_id',
        'chat_sessions',
        ['repository_id'],
    )

    # Backfill repository_id and clean title for legacy prefix-encoded sessions on PostgreSQL
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute(
            sa.text(
                f"""
                UPDATE chat_sessions
                SET
                    repository_id = substring(title FROM '^{_LEGACY_PREFIX}([0-9a-fA-F-]{{36}})\\|')::uuid,
                    title = CASE
                        WHEN split_part(title, '|', 2) <> '' THEN left(split_part(title, '|', 2), 255)
                        ELSE 'Architecture Chat'
                    END
                WHERE repository_id IS NULL
                  AND title ~ '^{_LEGACY_PREFIX}[0-9a-fA-F-]{{36}}\\|'
                """
            )
        )


def downgrade() -> None:
    op.drop_index('ix_chat_sessions_repository_id', table_name='chat_sessions')
    op.drop_column('chat_sessions', 'repository_id')
