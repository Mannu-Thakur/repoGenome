"""Persist Git history alongside its indexed revision."""
from alembic import op
import sqlalchemy as sa

revision = "004_git_snapshot_history"
down_revision = "003_enum_labels"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("repository_versions", sa.Column("git_commits", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("repository_versions", "git_commits")
