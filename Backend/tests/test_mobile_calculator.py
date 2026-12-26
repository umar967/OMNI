import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from Backend.mobile.calculator import KEYS, PACKAGE, SEQUENCE, calculator_persona, run


class CalculatorTests(unittest.TestCase):
    def setUp(self):
        self.driver = Mock(current_package=PACKAGE)
        self.controls = {key: Mock(id=key, text="") for key in [*KEYS, "formula", "result_final"]}
        self.controls["result_final"].text = "56"
        self.driver.find_elements.side_effect = lambda by, key: [self.controls[key.split("/")[-1]]]

    def test_mobile_preset_with_native_viewport(self):
        path = Path(__file__).resolve().parents[1] / "personas/mobile_user.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(calculator_persona(data)["name"], "Mobile User")
        data["profile"]["accessibility"] = {"screen_reader_required": True}
        with self.assertRaisesRegex(ValueError, "screen_reader_required"):
            calculator_persona(data)

    def test_verified_sequence(self):
        self.assertIn("Task completed", run(self.driver, {}, lambda p, v, taps: SEQUENCE[len(taps)])[1])

    def test_premature_equals_withheld_then_replanned(self):
        choices = iter(["=", *SEQUENCE])
        def choose(persona, visible, taps):
            self.assertEqual("=" in visible, taps == SEQUENCE[:-1])
            return next(choices)
        taps, conclusion = run(self.driver, {}, choose)
        self.assertEqual(taps, SEQUENCE)
        self.controls["eq"].click.assert_called_once()
        self.assertIn("Task completed", conclusion)

    def test_repeated_premature_equals_stops_without_dispatch(self):
        taps, conclusion = run(self.driver, {}, lambda *_: "=")
        self.assertEqual(taps, [])
        self.controls["eq"].click.assert_not_called()
        self.assertIn("withheld", conclusion)

    def test_model_stop_is_unverified(self):
        self.assertEqual(run(self.driver, {}, lambda *_: "stop"), ([], "Completion unverified."))

    def test_foreground_change_blocks_tap(self):
        def choose(*_):
            self.driver.current_package = "another.app"
            return "7"
        with self.assertRaises(RuntimeError):
            run(self.driver, {}, choose)
        self.controls["digit_7"].click.assert_not_called()
