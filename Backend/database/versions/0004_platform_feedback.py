"""Account-linked pilot surveys, independent of report annotations."""
from alembic import op

revision = "0004_platform_feedback"
down_revision = "0003_relational"


def upgrade():
    op.execute("""CREATE TABLE platform_feedback (
        id text PRIMARY KEY, username text NOT NULL REFERENCES accounts(username),
        submitted_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
        version text NOT NULL, evaluations integer NOT NULL,
        answers jsonb NOT NULL)""")
    op.execute("CREATE INDEX platform_feedback_history ON platform_feedback(username,submitted_at DESC)")
    op.execute("""CREATE TABLE survey_dismissals (
        username text PRIMARY KEY REFERENCES accounts(username))""")


def downgrade():
    op.drop_table("survey_dismissals")
    op.drop_table("platform_feedback")
