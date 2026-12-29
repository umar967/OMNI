"""Local PostgreSQL workspace with atomic JSON recovery copies."""
import hashlib
import json
import logging
import os
import time
from functools import lru_cache
from pathlib import Path

import sqlalchemy as sa
from . import relational
from sqlalchemy.dialects.postgresql import JSONB, insert

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ['OMNI_DATA_DIR']).resolve() if os.getenv('OMNI_CONTAINER_PILOT') == '1' else CODE
CONFIG = CODE.parent / ".omni-db"
FOLDERS = ("projects", "personas", "plans", "runs", "engineer_feedback", "results", "screenshot_meta")
documents = sa.Table("workspace_documents", sa.MetaData(),
    sa.Column("path", sa.Text, primary_key=True),
    sa.Column("category", sa.Text, nullable=False, index=True),
    sa.Column("digest", sa.String(64), nullable=False),
    sa.Column("payload", JSONB, nullable=False))
retry_at = 0


@lru_cache
def engine(admin=False):
    container = os.getenv('OMNI_CONTAINER_PILOT') == '1'
    password = Path('/run/secrets/db_password') if container and admin else CONFIG / ("password" if admin else "app_password")
    url = sa.URL.create("postgresql+psycopg", username="postgres" if admin else "omni_app",
                        password=password.read_text().strip(),
                        host="db" if container else "127.0.0.1", port=5432 if container else 55432, database="omni")
    return sa.create_engine(url, hide_parameters=True, pool_pre_ping=True,
                            connect_args={"connect_timeout": 2, "options": "-c statement_timeout=10000"})


def category(path):
    if not path.is_relative_to(ROOT) or path.suffix != ".json":
        return None
    parts = path.relative_to(ROOT).parts
    if parts[0] == "workspaces" and len(parts) >= 4:
        parts = parts[2:]
    if len(parts) == 2 and parts[0] in FOLDERS:
        return parts[0]
    if len(parts) == 3 and parts[0] == "results" and parts[1].startswith("exploration_"):
        return {"report.json":"results", "persona.json":"persona_snapshots"}.get(parts[2])


def sync(connection, path, raw):
    key = path.relative_to(ROOT).as_posix()
    digest = hashlib.sha256(raw).hexdigest()
    group = category(path)
    table = relational.TABLES[group]
    current = relational.fetch(connection, table, key, digest)
    if current is not None:
        if table == "reports" and path.name == "report.json":
            relational.update_history(connection, ROOT, key, current)
        return current
    data = json.loads(raw)
    values = dict(category=category(path), digest=digest, payload=data)
    statement = insert(documents).values(path=key, **values)
    connection.execute(statement.on_conflict_do_update(index_elements=["path"], set_=values))
    relational.project(connection, ROOT, key, group, data, digest)
    return data


def load(path):
    global retry_at
    raw = path.read_bytes()
    if category(path) and time.monotonic() >= retry_at:
        try:
            with engine().begin() as connection:
                return sync(connection, path, raw)
        except (sa.exc.SQLAlchemyError, OSError):
            retry_at = time.monotonic() + 30
            logging.warning("PostgreSQL unavailable. Using JSON recovery copies for 30 seconds.")
    return json.loads(raw)


def enabled(root):
    return root == ROOT and os.getenv("OMNI_STORAGE") != "json" and (CONFIG / "enabled").is_file()
