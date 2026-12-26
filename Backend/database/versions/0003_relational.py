"""Workspace-scoped relational records; original documents remain recoverable."""
from alembic import op

revision = "0003_relational"
down_revision = "0002_accounts"


def upgrade():
    op.execute("CREATE TABLE workspaces (id text PRIMARY KEY)")
    op.execute("INSERT INTO workspaces VALUES ('legacy')")
    op.execute("""INSERT INTO workspaces SELECT workspace FROM accounts WHERE workspace IS NOT NULL
                  ON CONFLICT DO NOTHING""")
    op.execute("ALTER TABLE accounts ADD FOREIGN KEY(workspace) REFERENCES workspaces(id)")
    op.execute("CREATE VIEW users AS SELECT username,display_name,role,workspace,active FROM accounts")
    for table, fields in {
        "projects": "name text, url text, description text",
        "personas": "name text, description text, schema_version text",
        "screenshots": "name text, source_url text",
        "test_plans": """instructions text, method text, url text, persona_id text, project_id text,
            FOREIGN KEY(workspace,persona_id) REFERENCES personas,
            FOREIGN KEY(workspace,project_id) REFERENCES projects""",
        "evaluation_runs": """status text, stage text, provider text, model text, plan_id text,
            FOREIGN KEY(workspace,plan_id) REFERENCES test_plans""",
        "reports": """task text, url text, task_outcome text, execution_status text, review_status text,
            persona_id text, project_id text, run_id text, kind text,
            FOREIGN KEY(workspace,persona_id) REFERENCES personas,
            FOREIGN KEY(workspace,project_id) REFERENCES projects,
            FOREIGN KEY(workspace,run_id) REFERENCES evaluation_runs""",
        "persona_snapshots": "name text, report_id text, FOREIGN KEY(workspace,report_id) REFERENCES reports",
    }.items():
        op.execute(f"""CREATE TABLE {table} (
            workspace text REFERENCES workspaces, id text, source_path text UNIQUE NOT NULL REFERENCES workspace_documents(path),
            digest text NOT NULL, created_at timestamptz, PRIMARY KEY(workspace,id), {fields})""")
    for table, fields in {
        "test_cases": "case_id text, title text, expected text, selected boolean",
        "findings": "issue text, severity text, category text, recommendation text",
        "task_objectives": "objective_id text, expected text, status text, verification_status text, actual text",
        "feedback": "feedback_id text, disposition text, comment text, severity text, finding_index integer",
        "interactions": "action text, target_label text, action_status text, dispatch_state text, result text",
    }.items():
        parent, key = ("test_plans","plan_id") if table == "test_cases" else ("reports","report_id")
        op.execute(f"""CREATE TABLE {table} (workspace text, {key} text, position integer,
            {fields}, PRIMARY KEY(workspace,{key},position),
            FOREIGN KEY(workspace,{key}) REFERENCES {parent} ON DELETE CASCADE)""")
    for table, fields in {
        "observations": "page_title text, control_count integer, text_status text",
        "evidence": "filename text, available boolean",
    }.items():
        op.execute(f"""CREATE TABLE {table} (workspace text, report_id text, step integer,
            phase text CHECK(phase IN ('before','after')), {fields},
            PRIMARY KEY(workspace,report_id,step,phase),
            FOREIGN KEY(workspace,report_id,step) REFERENCES interactions ON DELETE CASCADE)""")
    op.execute("ALTER TABLE reports ADD COLUMN history_digest text")
    op.execute("CREATE INDEX reports_run ON reports(workspace,run_id)")
    op.execute("CREATE INDEX plans_project ON test_plans(workspace,project_id)")
    op.execute("CREATE INDEX runs_plan ON evaluation_runs(workspace,plan_id)")
