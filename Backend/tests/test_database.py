import unittest
from unittest.mock import patch
from Backend import database


class DatabaseTests(unittest.TestCase):
    def test_allowlist(self):
        self.assertEqual(database.category(database.ROOT / "results/exploration_1/report.json"), "results")
        for name in ("browser_state.json", "history.json", "cookies.json"):
            self.assertIsNone(database.category(database.ROOT / "results/exploration_1" / name))

    def test_unavailable_database_uses_json(self):
        with patch.object(database, "retry_at", 0), patch.object(database, "engine", side_effect=OSError), self.assertLogs(level="WARNING"):
            data = database.load(database.ROOT / "personas/mobile_user.json")
            self.assertEqual(data["persona_id"], "mobile_user")

    def test_separate_workspaces_are_isolated(self):
        self.assertFalse(database.enabled(database.ROOT / "other"))
