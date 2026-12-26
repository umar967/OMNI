"""Store exact workspace records with indexed categories and stable relative paths."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001_workspace"
down_revision = None


def upgrade():
    op.create_table("workspace_documents",
        sa.Column("path", sa.Text, primary_key=True),
        sa.Column("category", sa.Text, nullable=False, index=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("payload", JSONB, nullable=False))
