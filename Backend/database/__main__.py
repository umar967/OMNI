"""Run migrations, import and verify every allowed file before enabling local storage."""
from collections import Counter
import json
import secrets
from psycopg import sql
from alembic import command
from alembic.config import Config
import sqlalchemy as sa
from . import ROOT, CONFIG, FOLDERS, category, documents, engine, sync


def migrate():
    command.upgrade(Config(str(ROOT.parent / "alembic.ini")), "head")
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
        if not admin.scalar(sa.text("SELECT count(*) FROM accounts")):
            code = CONFIG / "setup-code"
            if not code.exists():
                with code.open("x") as stream:
                    stream.write(secrets.token_urlsafe(24))
    counts = Counter()
    paths = [p for folder in FOLDERS for p in (ROOT / folder).glob("*.json")]
    paths.extend((ROOT / "results").glob("exploration_*/*.json"))
    with engine().begin() as connection:
        for path in sorted(paths):
            group = category(path)
            if not group:
                continue
            raw = path.read_bytes()
            sync(connection, path, raw)
            stored = connection.scalar(sa.select(documents.c.payload).where(
                documents.c.path == path.relative_to(ROOT).as_posix()))
            if stored != json.loads(raw) or raw != path.read_bytes():
                raise RuntimeError(f"Verification failed for {path.name}")
            counts[group] += 1
    (CONFIG / "enabled").touch()
    print("Verified", sum(counts.values()), dict(counts))


if __name__ == "__main__":
    migrate()
