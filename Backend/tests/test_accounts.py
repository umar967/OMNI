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
        self.enterContext(patch.object(auth.signup_mail, "pending", {}))
        self.enterContext(patch.object(auth.signup_mail, "sent", []))
        self.delivery = self.enterContext(patch.object(auth.signup_mail, "deliver"))
        self.admin = TestClient(app, headers=HEADERS)
        self.owner = TestClient(app, headers=HEADERS)
        self.user = TestClient(app, headers=HEADERS)
        self.credentials = dict(username="owner@example.invalid",password="test-only-owner")
        with self.engine.begin() as conn:
            auth.create(conn,"Admin","test-only-admin","admin",None)
            auth.create(conn,self.credentials["username"],self.credentials["password"],"engineer","legacy")

    def signup(self, body):
        response = self.user.post("/api/auth/signup",json=body)
        self.assertEqual(response.json(), {"verification_required":True})
        self.assertIsNone(self.user.get("/api/auth/session").json()["role"])
        address, code = self.delivery.call_args.args
        self.assertEqual(address,body["username"].lower())
        return self.user.post("/api/auth/signup",json=dict(body,code=code))

    def test_code_bound_to_email_and_single_use(self):
        body = dict(username='test@example.invalid',password='12345678')
        send = lambda **updates: self.user.post('/api/auth/signup',json=body | updates)
        self.assertEqual(send(password='1234567').status_code,400)
        self.delivery.assert_not_called()
        self.assertEqual(send().json(),{'verification_required':True})
        code = self.delivery.call_args.args[1]
        self.assertEqual(send().status_code,429)
        self.assertEqual(send(username='other@example.invalid',code=code).status_code,400)
        self.assertEqual(send(code='invalid').status_code,400)
        self.assertEqual(self.user.post('/api/auth/login',json=body).status_code,401)
        self.assertEqual(send(code=code).json()['role'],'engineer')
        self.assertEqual(send(code=code).status_code,400)

    def test_expiry_attempt_limit_and_resend(self):
        address = 'test@example.invalid'
        mail = auth.signup_mail
        with patch.object(mail,'monotonic',return_value=0) as clock, patch.object(mail.secrets,'randbelow',side_effect=[1,2,3]):
            mail.request_code(address)
            for _ in range(5):
                self.assertRaises(auth.HTTPException,mail.consume,address,'999999')
            self.assertRaises(auth.HTTPException,mail.consume,address,'000001')
            clock.return_value=60
            mail.request_code(address)
            clock.return_value=120
            mail.request_code(address)
            self.assertRaises(auth.HTTPException,mail.consume,address,'000002')
            clock.return_value=720
            self.assertRaises(auth.HTTPException,mail.consume,address,'000003')

    def test_mail_failure_is_private_and_blocks_signup(self):
        self.delivery.side_effect = OSError("private SMTP error")
        result=self.user.post('/api/auth/signup',json=self.credentials)
        self.assertEqual(result.status_code,503)
        self.assertNotIn("private SMTP error",result.text)
        self.assertFalse(auth.signup_mail.pending)

    def test_roles_and_workspace_isolation(self):
        self.assertEqual(self.admin.get("/api/projects").status_code,401)
        self.assertEqual(self.admin.post("/api/auth/login",json=dict(username="Admin",password="test-only-admin")).json()["role"],"admin")
        self.assertEqual(self.admin.get("/api/reports").status_code,403)
        self.assertEqual(self.owner.post("/api/auth/login",json=self.credentials).status_code,200)
        self.assertEqual(self.owner.get("/api/admin/overview").status_code,403)
        storage.write(storage.safe_file("projects","private"),{"name":"Existing"})
        self.assertEqual(self.owner.get("/api/projects").json()[0]["name"],"Existing")
        new = dict(username="new@example.invalid",password="synthetic-password",role="admin")
        self.assertEqual(self.signup(new).json()["role"],"engineer")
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
        self.assertEqual(self.signup(dict(credentials,display_name=' River ')).json()['display_name'],'River')
        self.user.post('/api/auth/logout')
        self.assertEqual(self.user.post('/api/auth/login',json=credentials).json()['display_name'],'River')
        self.assertEqual(self.user.get('/api/auth/session').json()['username'],credentials['username'])

    def test_signup_cannot_create_admin(self):
        for username in ("Admin", "admin", "plain-name"):
            response = self.user.post("/api/auth/signup",json=dict(username=username,password="synthetic-password",role="admin"))
            self.assertEqual(response.status_code,400)
        self.assertEqual(self.user.post("/api/auth/login",json=dict(username="Admin",password="incorrect")).status_code,401)
        self.assertEqual(self.user.post("/api/auth/setup",json={}).status_code,401)
