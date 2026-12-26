"""Local account identities. The legacy workspace belongs to one engineer."""
from alembic import op
import sqlalchemy as sa

revision = "0002_accounts"
down_revision = "0001_workspace"


def upgrade():
    op.create_table("accounts",
        sa.Column("username", sa.Text, primary_key=True),
        sa.Column("display_name", sa.Text, nullable=False),
        sa.Column("password_hash", sa.Text, nullable=False),
        sa.Column("role", sa.Text, nullable=False),
        sa.Column("workspace", sa.Text, unique=True),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.CheckConstraint("role IN ('admin','engineer')"))
