"""Run migrations, import and verify every allowed file before enabling local storage."""
from collections import Counter
from pathlib import Path
import json
import secrets
from psycopg import sql
from alembic import command
from alembic.config import Config
import sqlalchemy as sa
from . import relational
from . import ROOT, CONFIG, FOLDERS, category, documents, engine, sync


def migrate():
    command.upgrade(Config(str(Path(__file__).resolve().parents[2] / "alembic.ini")), "head")
    password = CONFIG / "app_password"
    if not password.exists():
        with password.open("x") as stream:
            stream.write(secrets.token_hex(32))
    with engine(admin=True).begin() as admin:
        if not admin.scalar(sa.text("SELECT 1 FROM pg_roles WHERE rolname='omni_app'")):
            with admin.connection.driver_connection.cursor() as cursor:
                cursor.execute(sql.SQL("CREATE ROLE omni_app LOGIN PASSWORD {}").format(
                    sql.Literal(password.read_text().strip())))
        admin.execute(sa.text("GRANT SELECT, INSERT, UPDATE ON workspace_documents TO omni_app"))
        admin.execute(sa.text("GRANT SELECT, INSERT, UPDATE(active) ON accounts TO omni_app"))
        admin.execute(sa.text("GRANT SELECT, INSERT ON platform_feedback, survey_dismissals TO omni_app"))
        admin.execute(sa.text("GRANT SELECT ON users TO omni_app"))
        admin.execute(sa.text("GRANT SELECT, INSERT ON workspaces TO omni_app"))
        tables = set(relational.TABLES.values()) | set(relational.CHILDREN) | {"observations","evidence"}
        admin.execute(sa.text("GRANT SELECT, INSERT, UPDATE ON " + ", ".join(sorted(tables)) + " TO omni_app"))
        admin.execute(sa.text("GRANT DELETE ON " + ", ".join(relational.CHILDREN) + " TO omni_app"))
    counts = Counter()
    paths = []
    for root in [ROOT, *(ROOT / "workspaces").glob("*")]:
        paths.extend(p for folder in FOLDERS for p in (root / folder).glob("*.json"))
        paths.extend(root.glob("results/exploration_*/report.json"))
        paths.extend(root.glob("results/exploration_*/persona.json"))
    with engine().begin() as connection:
        connection.execute(sa.text("SET LOCAL statement_timeout = '120s'"))
        for path in sorted(paths, key=lambda p:list(relational.TABLES).index(category(p))):
            if not path.resolve().is_relative_to(ROOT):
                raise RuntimeError("Source outside workspace")
            raw = path.read_bytes()
            sync(connection, path, raw)
            if raw != path.read_bytes():
                raise RuntimeError(f"Source changed during import: {path.name}")
        records = connection.execute(sa.select(documents).order_by(
            sa.case({name:i for i,name in enumerate(relational.TABLES)}, value=documents.c.category))).mappings()
        for row in records:
            key, group = row["path"], row["category"]
            if group not in relational.TABLES:
                continue
            path = ROOT / key
            if not path.resolve().is_relative_to(ROOT) or category(path) != group:
                raise RuntimeError("Invalid document path")
            if path.is_file() and json.loads(path.read_bytes()) != row["payload"]:
                raise RuntimeError(f"Verification failed for {path.name}")
            relational.project(connection, ROOT, key, group, row["payload"], row["digest"], refresh=True)
            if relational.fetch(connection, relational.TABLES[group], key, row["digest"]) != row["payload"]:
                raise RuntimeError(f"Relational read mismatch for {path.name}")
            counts[group] += 1
        for group, table in relational.TABLES.items():
            if table != "feedback":
                count = connection.scalar(sa.text(f"SELECT count(*) FROM {table}"))
                if count != counts[group]:
                    raise RuntimeError(f"Relational count mismatch for {table}")
    (CONFIG / "enabled").touch()
    print("Verified", sum(counts.values()), dict(counts))


if __name__ == "__main__":
    migrate()
