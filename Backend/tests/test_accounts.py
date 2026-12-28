"""Account fixtures using an isolated SQL database and synthetic credentials."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sqlalchemy as sa
from fastapi.testclient import TestClient
from Backend.app import auth, storage
from Backend.app.server import app

HEADERS = {"X-OMNI-Client":"workspace"}


def engineer_session(test):
    test.enterContext(patch.object(auth, "identify", return_value={
        "username":"visitor", "display_name":"Visitor", "role":"engineer", "workspace":"legacy"}))


def test_engine(root):
    engine = sa.create_engine("sqlite:///" + str(root / "accounts.sqlite"), poolclass=sa.pool.NullPool)
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE workspaces(id TEXT PRIMARY KEY)"))
        conn.execute(sa.text("""CREATE TABLE accounts(username TEXT PRIMARY KEY, display_name TEXT,
            password_hash TEXT, role TEXT, workspace TEXT UNIQUE, active BOOLEAN)"""))
    return engine


class AccountTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(storage, "ROOT", root))
        self.engine = test_engine(root)
        self.addCleanup(self.engine.dispose)
        self.enterContext(patch.object(auth, "engine", return_value=self.engine))
        self.enterContext(patch.object(auth, "sessions", {}))
        self.enterContext(patch.object(auth, "failures", []))
        self.admin = TestClient(app, headers=HEADERS)
        self.owner = TestClient(app, headers=HEADERS)
        self.user = TestClient(app, headers=HEADERS)
        self.credentials = dict(username="owner@example.invalid",password="test-only-owner")
        with self.engine.begin() as conn:
            auth.create(conn,"Admin","test-only-admin","admin",None)
            auth.create(conn,self.credentials["username"],self.credentials["password"],"engineer","legacy")

    def test_roles_and_workspace_isolation(self):
        self.assertEqual(self.admin.get("/api/projects").status_code,401)
        self.assertEqual(self.admin.post("/api/auth/login",json=dict(username="Admin",password="test-only-admin")).json()["role"],"admin")
        self.assertEqual(self.admin.get("/api/reports").status_code,403)
        self.assertEqual(self.owner.post("/api/auth/login",json=self.credentials).status_code,200)
        self.assertEqual(self.owner.get("/api/admin/overview").status_code,403)
        storage.write(storage.safe_file("projects","private"),{"name":"Existing"})
        self.assertEqual(self.owner.get("/api/projects").json()[0]["name"],"Existing")
        new = dict(username="new@example.invalid",password="synthetic-password",role="admin")
        self.assertEqual(self.user.post("/api/auth/signup",json=new).json()["role"],"engineer")
        self.assertEqual(self.user.get("/api/projects").json(),[])
        self.assertNotIn("password",self.admin.get("/api/admin/overview").text)
        self.assertEqual(self.admin.post("/api/admin/access",json=dict(username="new@example.invalid",active=False)).status_code,200)
        self.assertEqual(self.user.get("/api/projects").status_code,401)
        self.assertEqual(self.user.post("/api/auth/login",json=new).status_code,401)
        self.owner.post("/api/auth/logout")
        self.assertEqual(self.owner.get("/api/projects").status_code,401)

    def test_signup_display_name_survives_login(self):
        credentials = dict(username='river@example.invalid', password='synthetic-password')
        for name in ('  ', 'Admin', 'user@example.invalid', 'x'*81):
            self.assertEqual(self.user.post('/api/auth/signup',json=dict(credentials,display_name=name)).status_code,400)
        self.assertEqual(self.user.post('/api/auth/signup',json=dict(credentials,display_name=' River ')).json()['display_name'],'River')
        self.user.post('/api/auth/logout')
        self.assertEqual(self.user.post('/api/auth/login',json=credentials).json()['display_name'],'River')
        self.assertEqual(self.user.get('/api/auth/session').json()['username'],credentials['username'])

    def test_signup_cannot_create_admin(self):
        for username in ("Admin", "admin", "plain-name"):
            response = self.user.post("/api/auth/signup",json=dict(username=username,password="synthetic-password",role="admin"))
            self.assertEqual(response.status_code,400)
        self.assertEqual(self.user.post("/api/auth/login",json=dict(username="Admin",password="incorrect")).status_code,401)
        self.assertEqual(self.user.post("/api/auth/setup",json={}).status_code,401)
