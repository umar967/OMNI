import unittest
from unittest.mock import Mock

from Backend.objectives import assess_report, final_inspection
from Backend.task_outcomes import TaskContract


class GenericCartTests(unittest.TestCase):
    def setUp(self):
        self.title = "Botanical Anti-Lice Oil"
        self.cart = dict(visible_text=f"Your cart\n{self.title}\nRemove item\nSubtotal",
                         controls=[dict(name="Quantity for " + self.title, type="number", value="1")])
        self.report = dict(task="Add an anti-lice oil to the cart", url="https://store.test/")
        self.history = [dict(step=1, before=dict(url=self.report["url"], visible_text=self.title),
                             decision=dict(action="click"), target_label="Add to cart",
                             action_status="executed", dispatch_state="acknowledged", after=self.cart),
                        dict(step=2, decision=dict(action="stop", reason="Task completed"), after=self.cart)]

    def outcome(self):
        assess_report(self.report, self.history)
        return self.report["objective_report"]["executive_status"]

    def test_branded_cart_without_endpoint_or_screenshot(self):
        self.assertEqual(self.outcome(), "TASK COMPLETED")
        self.assertEqual(self.report["task_outcome"], "verified_complete")

    def test_wrong_quantity(self):
        self.cart["controls"][0]["value"] = "2"
        self.assertEqual(self.outcome(), "TASK NOT COMPLETED")

    def test_wrong_product(self):
        self.cart["controls"][0]["name"] = "Quantity for Shampoo"
        self.cart["visible_text"] = "Your cart\nShampoo\n1 item\nRemove item\nSubtotal"
        self.assertEqual(self.outcome(), "TASK NOT COMPLETED")

    def test_claim_without_quantity(self):
        self.cart["controls"] = []
        self.assertEqual(self.outcome(), "COMPLETION UNVERIFIED")

    def test_final_read_takes_precedence(self):
        self.history[-1]["after"] = {}
        observe, release = Mock(return_value=(self.cart, {})), Mock()
        page = Mock()
        final_inspection(self.report, TaskContract(description=self.report["task"]), page, observe, release)
        observe.assert_called_once_with(page)
        release.assert_called_once_with({})
        self.assertFalse(page.mock_calls)
        self.assertEqual(self.outcome(), "TASK COMPLETED")

    def test_failed_final_read(self):
        final_inspection(self.report, TaskContract(description=self.report["task"]), Mock(),
                         Mock(side_effect=RuntimeError), Mock())
        self.assertEqual(self.outcome(), "COMPLETION UNVERIFIED")
