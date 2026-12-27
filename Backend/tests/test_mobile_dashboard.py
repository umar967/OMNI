import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from Backend.app import server, storage
from Backend.app.schemas import PlanInput
from Backend.mobile import dashboard
from Backend.mobile.calculator import arithmetic, PACKAGE, BUTTONS


class MobileDashboardTests(unittest.TestCase):
    def test_task_validation(self):
        self.assertEqual(arithmetic("Multiply 12 by 6"), (list("12×6="), "72"))
        for task in ("open settings", "1/0", "1/3", "2+3 then delete history"):
            with self.assertRaises(ValueError):
                arithmetic(task)

    def test_mobile_plan_run_report(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(storage, "ROOT", Path(tmp)):
            preset = storage.DEFAULT_ROOT / "personas/mobile_user.json"
            storage.save_persona("phone", json.loads(preset.read_text(encoding="utf8")))
            plan = server.create_plan(PlanInput(method="mobile", url="Google Calculator", instructions="Multiply 12 by 6",
                                                device_serial="fixture", persona_id="phone"))
            storage.write(storage.safe_file("runs","test"), dict(logs=[]))
            plan['cases'][0]['expected'] = 'PRIVATE_MOBILE_CHECK'
            driver = Mock(current_package=PACKAGE)
            controls = {key:Mock(id=key, text="") for key in [*BUTTONS, "formula","result_final"]}
            controls["result_final"].text = "72"
            driver.find_elements.side_effect = lambda by, key: [controls[key.split("/")[-1]]]
            with patch.object(dashboard, "connect", return_value=driver), patch("Backend.mobile.calculator.request_json",
                    side_effect=[{"key":key} for key in "12×6="]) as decide, patch.object(dashboard,"request_json",return_value={"comment":"I could follow the recorded sequence."}) as feedback:
                server.evaluate_run("test",plan)
            self.assertNotIn('PRIVATE_MOBILE_CHECK', str(decide.call_args_list + feedback.call_args_list))
            self.assertNotIn('Task completed', feedback.call_args.args[0])
            report = server.get_report("test")
            self.assertEqual(report["taps"],list("12×6="))
            self.assertEqual([c["status"] for c in report["case_results"]],
                             ["Passed", "Passed", "Unverified", "Unverified"])
            self.assertIn("observed final result 72",report["conclusion"])
            self.assertTrue(report["feedback"])
            self.assertEqual(report["kind"],"mobile")
            driver.quit.assert_called_once()
