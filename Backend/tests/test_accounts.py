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
        conn.execute(sa.text("CREATE TABLE evaluation_runs(workspace TEXT,status TEXT)"))
        from alembic.migration import MigrationContext
        from alembic.operations import Operations
        from importlib import import_module
        migration = import_module("Backend.database.versions.0004_platform_feedback")
        with patch.object(migration, "op", Operations(MigrationContext.configure(conn))):
            migration.upgrade()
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

    def test_pilot_proxy_allows_only_exact_survey_writes(self):
        config = (Path(__file__).resolve().parents[2] / "Caddyfile.pilot").read_text()
        writes = config.split("@writes {", 1)[1].split("not path ", 1)[1].splitlines()[0].split()
        self.assertEqual({p for p in writes if p.startswith("/api/survey")},
                         {"/api/survey", "/api/survey/dismiss"})
        self.assertNotIn("/api/admin/surveys", writes)

    def test_platform_survey(self):
        self.owner.post('/api/auth/login',json=self.credentials)
        self.admin.post('/api/auth/login',json=dict(username='Admin',password='test-only-admin'))
        url = '/api/survey'
        self.assertFalse(self.owner.get(url).json()['invite'])
        with self.engine.begin() as conn:
            conn.execute(sa.text("INSERT INTO evaluation_runs VALUES ('legacy','completed')"),[{}]*3)
        self.assertTrue(self.owner.get(url).json()['invite'])
        for _ in range(2):
            self.assertEqual(self.owner.post(url+'/dismiss').json(), {'invite': False})
        self.assertFalse(self.owner.get(url).json()['invite'])
        body = dict(overall=5,ease=4,realism=3,usefulness=4,recommend=10,overlooked='Yes',
                    reuse='Maybe',pay='Depends on pricing',monthly_pkr=1500)
        for invalid in [dict(username='other'),dict(overall=6),dict(monthly_pkr=-1),dict(pay='No')]:
            self.assertEqual(self.owner.post(url,json=body|invalid).status_code,422)
        for comment in ['', 'Great']:
            self.assertEqual(self.owner.post(url,json=body|dict(comments=comment)).status_code,201)
        self.assertEqual(self.owner.get(url).json()['latest']['answers']['monthly_pkr'],1500)
        self.assertEqual(self.owner.get('/api/admin/surveys').status_code,403)
        self.assertEqual(self.admin.get(url).status_code,403)
        rows=self.admin.get('/api/admin/surveys').json()
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['evaluations'],3)
        self.assertEqual(rows[0]['username'],self.credentials['username'])
        self.signup(dict(username='new@example.invalid',password='synthetic-password'))
        self.assertIsNone(self.user.get(url).json()['latest'])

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

    def test_pilot_admin_requires_operator_on_every_request(self):
        with patch.dict(auth.os.environ, OMNI_CONTAINER_PILOT="1"):
            body = dict(username="Admin", password="test-only-admin")
            operator = {"X-Omni-Operator": "1"}
            self.assertEqual(self.admin.post("/api/auth/login", json=body).status_code, 401)
            self.assertEqual(self.admin.post("/api/auth/login", json=body, headers=operator).status_code, 200)
            self.assertIsNone(self.admin.get("/api/auth/session").json()["role"])
            self.assertEqual(self.admin.get("/api/admin/overview").status_code, 401)
            self.assertEqual(self.admin.get("/api/admin/overview", headers=operator).status_code, 200)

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

    def test_verified_signup_in_chrome(self):
        import socket
        import threading
        import time
        import uvicorn
        from playwright.sync_api import sync_playwright

        sock = self.enterContext(socket.socket())
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 8)
        self.addCleanup(setattr, server, "should_exit", True)
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        self.assertTrue(server.started)
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel="chrome", headless=True)
        self.addCleanup(browser.close)
        page = browser.new_page()
        page.set_default_timeout(10000)
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        page.goto(url + "/#signup")
        page.fill("#account-name", "Pilot Engineer")
        page.fill("#account-email", "pilot@example.invalid")
        for field in ["#account-password", "#account-confirm"]:
            page.fill(field, "abcd1234")
        page.click("form button.primary")
        page.wait_for_selector("#signup-code")
        self.assertEqual(page.request.get(url + "/api/projects").status, 401)
        page.fill("#signup-code", self.delivery.call_args.args[1])
        page.click("form button.primary")
        page.wait_for_selector(".perspective-hero")
        self.assertIn("Pilot Engineer", page.locator("body").inner_text())
        page.locator('[data-id="feedback"]').click()
        for field in ('overall','ease','realism','usefulness'):
            page.locator(f'[name="{field}"][value="5"]').check()
        for field in ('pay','reuse','overlooked'):
            page.select_option(f'[name="{field}"]','Yes')
        page.select_option('[name="recommend"]','9')
        page.fill('[name="monthly_pkr"]','1250')
        page.fill('[name="comments"]','Pilot thoughts')
        page.click('[data-form="survey"] button.primary')
        page.get_by_text("Update feedback").wait_for(timeout=5000)
        page.reload()
        self.assertEqual(page.input_value('[name="monthly_pkr"]'),'1250')
        self.assertEqual(page.input_value('[name="comments"]'),'Pilot thoughts')
        self.assertEqual(page.request.get(url + "/api/admin/overview").status, 403)
        login = page.request.post(url + '/api/auth/login',headers=HEADERS,
            data=dict(username='Admin',password='test-only-admin'))
        self.assertEqual(login.status,200)
        page.goto(url + '/')
        page.locator('#survey-analytics summary').click(timeout=5000)
        self.assertIn('Pilot thoughts',page.locator('#survey-analytics').inner_text())
        page.select_option('[name="rating"]','1')
        page.click('[data-form="survey-filter"] button.primary')
        page.get_by_text('No matching responses.').wait_for(timeout=3000)
        with page.expect_download(timeout=3000) as download:
            page.select_option('[name="rating"]','5')
            page.click('[data-form="survey-filter"] button.primary')
            page.click('[data-action="survey-csv"]')
        self.assertIn('Pilot thoughts',download.value.path().read_text())


class PilotMailTests(unittest.TestCase):
    def test_smtp_login_can_differ_from_sender(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            secret = Path(tmp) / "password"
            secret.write_text("synthetic-token\n")
            with patch.dict(os.environ, OMNI_SMTP_HOST="smtp.example.invalid",
                            OMNI_SMTP_PORT="587", OMNI_SMTP_USER="relay",
                            OMNI_SMTP_FROM="pilot@example.invalid",
                            OMNI_SMTP_PASSWORD_FILE=str(secret)), patch("smtplib.SMTP") as smtp:
                auth.signup_mail.deliver("test@example.invalid", "123456")
                client = smtp.return_value
                client.starttls.assert_called_once()
                client.login.assert_called_once_with("relay", "synthetic-token")
                msg = client.send_message.call_args.args[0]
                self.assertEqual(msg["From"], "pilot@example.invalid")
                self.assertNotIn("synthetic-token", str(msg))

    def test_daily_limit_blocks_delivery(self):
        mail = auth.signup_mail
        with patch.object(mail, "sent", [mail.monotonic() - 120] * 100), patch.object(mail, "deliver") as deliver:
            with self.assertRaises(auth.HTTPException) as error:
                mail.request_code("test@example.invalid")
            self.assertEqual(error.exception.status_code, 429)
            deliver.assert_not_called()
