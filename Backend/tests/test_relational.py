"""Run with OMNI_TEST_POSTGRES=1 after migration. All fixture writes roll back."""
import json
import os
import unittest
import uuid
from sqlalchemy import text
from Backend import database as db


@unittest.skipUnless(os.getenv("OMNI_TEST_POSTGRES") == "1", "Requires local PostgreSQL")
class RelationalTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.engine().connect()
        self.addCleanup(self.conn.close)
        self.workspace = uuid.uuid4().hex
        self.conn.execute(text("INSERT INTO workspaces(id) VALUES (:w)"), dict(w=self.workspace))

    def save(self, folder, data):
        path = db.ROOT / "workspaces" / self.workspace / folder / "sample.json"
        raw = json.dumps(data).encode()
        for _ in range(2):
            self.assertEqual(db.sync(self.conn,path,raw), data)

    def count(self, table):
        return self.conn.scalar(text(f"SELECT count(*) FROM {table} WHERE workspace=:w"),dict(w=self.workspace))

    def test_repeated_and_changed_records(self):
        self.save("projects",dict(name="One"))
        self.save("personas",dict(profile=dict(name="Visitor")))
        self.save("plans",dict(project_id="sample",persona_id="sample",cases=[dict(title="Review",selected=True)]))
        self.save("runs",dict(plan=dict(id="sample"), status="completed"))
        self.save("results",dict(run_id="sample",kind="mobile",taps=["1","+"],findings=[dict(issue="Example")]))
        self.save("engineer_feedback",[dict(disposition="accepted",finding_index=0)])
        for table in ("projects","personas","test_cases","evaluation_runs","reports","feedback","findings"):
            self.assertEqual(self.count(table),1)
        self.assertEqual(self.count("interactions"),2)
        self.save("results",dict(run_id="sample",kind="mobile",taps=["1","+","2","="],findings=[]))
        self.assertEqual(self.count("findings"),0)
        self.assertEqual(self.count("interactions"),4)

    def test_no_cross_workspace_link(self):
        self.save("plans",dict(persona_id="first_time_user"))
        self.assertIsNone(self.conn.scalar(text("SELECT persona_id FROM test_plans WHERE workspace=:w"),
                                           dict(w=self.workspace)))
