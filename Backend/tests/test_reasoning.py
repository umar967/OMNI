"""17C.1 contract tests. No real key, browser target or external model."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from Backend import explore_website as cli
from Backend.agents import gemini_requests as gemini
from Backend.agents import reasoning as ai
from Backend.agents.exploration_agent import explore_next, review_run
from Backend.agents.persona_agent import evaluate_ux
from Backend.app import live, server, storage as db
from Backend.mobile.calculator import decide
from Backend.tests.test_persona_feedback import interaction


class ScriptedProvider:
    """Test-only adapter. Replies are finite, ordered and never fall back to Gemini."""
    name = "fixture"

    def __init__(self, *script):
        self.script = iter(script)
        self.turns = []

    def model(self):
        return "fixture-model"

    def configured(self):
        return True

    def valid_model(self, model):
        return model == self.model()

    def verify_access(self, key, model):
        raise AssertionError("A scripted run must not verify a network credential")

    def respond(self, turn):
        self.turns.append(turn)
        reply = next(self.script)
        if isinstance(reply, Exception):
            raise reply
        return ai.Reply(deepcopy(reply))


CLICK = dict(action="click", target=0, value="", reason="Open details", area="Details")
STOP = dict(action="stop", target=-1, value="", reason="Done", area="Details")
FEEDBACK = {"persona_feedback": {"overall_impression": {"comment": "I saw the details."}}}
VIEW = dict(url="https://shop.test/", visible_text="Details", controls=[
    dict(id=0, tag="button", type="button", name="Details", disabled=False)])


class ReasoningTests(unittest.TestCase):
    def test_usage_is_scoped_and_missing_is_not_zero(self):
        with ai.measure(), ai.using_provider(ScriptedProvider(FEEDBACK)):
            review_run({"name":"Visitor"}, [interaction()])
            metrics = ai.usage()
            self.assertEqual(metrics["calls"],1)
            self.assertIsNone(metrics["input_tokens"])
            self.assertNotIn("Visitor",str(metrics))
            self.assertNotIn("details",str(metrics))
        self.assertEqual(ai.usage()["calls"],0)

    def test_paired_replay_preserves_actions_and_reduces_repetition(self):
        from Backend.research.benchmark_turns import cases, prompts
        for _,_,person,view,history in cases():
            pair = prompts(person,view,history)
            self.assertLess(len(pair["optimized"]),len(pair["previous"]))
            for mode in pair.values():
                self.assertIn(person['task'],mode)
            rows = json.loads(pair["optimized"].split("PREVIOUS ACTIONS AND RESULTS: ")[1].splitlines()[0])
            self.assertEqual([r['action'] for r in rows],["click"]*len(history))
            self.assertEqual([r['result'] for r in rows],["executed"]*len(history))

    def test_explicit_purposes_and_private_fields(self):
        fake = ScriptedProvider(CLICK, FEEDBACK, {"findings": []}, {"key": "7"}, {"findings": []})
        person = dict(name="Visitor", goal="Find details", criteria=["hidden-marker"])
        view = deepcopy(VIEW)
        view["controls"][0]["target_snapshot"] = {"selector": "hidden-marker"}
        with ai.using_provider(fake), patch.object(gemini.genai, "Client") as client:
            self.assertEqual(explore_next(person, view, []), CLICK)
            review = review_run(person, [interaction()], {"reason": "hidden-marker"}, technical_analysis=True)
            self.assertEqual(review["persona_feedback"], FEEDBACK["persona_feedback"])
            self.assertEqual(review["_analysis_status"], "received")
            self.assertEqual(decide(person, ["7"], []), "7")
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "test.png"
                path.write_bytes(b"fixture-image")
                self.assertEqual(evaluate_ux(person, "Find details", path)["findings"], [])
            client.assert_not_called()
        self.assertEqual([t.purpose for t in fake.turns], [
            ai.Purpose.DECISION, ai.Purpose.FEEDBACK, ai.Purpose.ANALYSIS,
            ai.Purpose.MOBILE_DECISION, ai.Purpose.SCREENSHOT])
        self.assertEqual(fake.turns[-1].image, ai.Image(b"fixture-image", "image/png"))
        self.assertNotIn("fixture-image", repr(fake.turns))
        for turn in fake.turns:
            self.assertNotIn("hidden-marker", turn.prompt + json.dumps(turn.schema))
            if turn.schema:
                self.assertEqual(turn.schema["type"], "object")
                self.assertIsNone(turn.image)

    def test_malformed_or_interrupted_turn_never_falls_back(self):
        with patch.object(gemini.genai, "Client") as client:
            for invalid in ([], {}, dict(CLICK, target=True), dict(CLICK, action="delete"),
                            dict(CLICK, experience_note=42)):
                with self.subTest(invalid=invalid), ai.using_provider(ScriptedProvider(invalid)):
                    with self.assertRaises(ai.InvalidResponse):
                        explore_next({"name": "Visitor"}, VIEW, [])
            with ai.using_provider(ScriptedProvider(RuntimeError("secret-marker"))):
                with self.assertRaises(ai.ModelRequestError) as error:
                    explore_next({"name": "Visitor"}, VIEW, [])
                self.assertNotIn("secret-marker", str(error.exception))
            with ai.using_provider(ScriptedProvider({"persona_feedback": []})):
                with self.assertRaises(ai.InvalidResponse):
                    review_run({"name": "Visitor"}, [interaction()])
            client.assert_not_called()

    def test_bounded_history_and_extra_decision_fields(self):
        history = [interaction() for _ in range(26)]
        history[0]["before"]["visible_text"] = "old-private-observation"
        fake = ScriptedProvider(dict(CLICK, task_outcome="completed", selector="untrusted-selector"))
        with ai.using_provider(fake):
            action = explore_next({"name":"Visitor", "task":"Find exact product"}, VIEW, history)
        self.assertEqual(action, CLICK)
        self.assertIn("Find exact product", fake.turns[0].prompt)
        self.assertNotIn("old-private-observation", fake.turns[0].prompt)

    def test_analysis_failure_preserves_feedback_and_schema_version_fails_closed(self):
        fake = ScriptedProvider(FEEDBACK, {"findings": "bad"})
        with ai.using_provider(fake):
            with self.assertRaises(ai.ModelRequestError) as raised:
                ai.respond(ai.Turn(ai.Purpose.FEEDBACK, "prompt", None, version=99))
            self.assertEqual(raised.exception.kind, "unsupported")
            self.assertFalse(fake.turns)
            result = review_run({"name":"Visitor"}, [interaction()], technical_analysis=True)
        self.assertEqual(result["_analysis_status"], "unavailable")
        self.assertEqual(result["persona_feedback"], FEEDBACK["persona_feedback"])

    def test_usage_schema_and_screenshot_conversion(self):
        schema = {"type": "object", "properties": {"names": {"type": "array", "items": {"type": "string"}}}}
        turn = ai.Turn(ai.Purpose.FEEDBACK, "private-prompt", schema)
        usage = SimpleNamespace(prompt_token_count=17, candidates_token_count=3, cached_content_token_count=0)
        with patch.object(gemini.genai, "Client") as client, ai.run_context("fixture", "gemini-test", Mock()):
            send = client.return_value.__enter__.return_value.models.generate_content
            send.return_value = SimpleNamespace(text="{}", usage_metadata=usage)
            reply = ai.respond(turn)
            self.assertEqual((reply.input_tokens, reply.output_tokens, reply.cached_tokens), (17, 3, 0))
            self.assertGreaterEqual(reply.latency_ms, 0)
            self.assertEqual(schema["properties"]["names"]["items"]["type"], "string")
            self.assertNotIn("private-prompt", repr(turn))
            send.return_value = SimpleNamespace(text='{"findings":[]}')
            image = ai.Image(b"png", "image/png")
            self.assertIsNone(ai.respond(ai.Turn(ai.Purpose.SCREENSHOT, "describe", None, image)).input_tokens)
            self.assertEqual(send.call_args.kwargs["contents"][1].inline_data.data, b"png")
            with self.assertRaises(ai.ModelRequestError):
                ai.respond(ai.Turn(ai.Purpose.FEEDBACK, "bad", schema, image))
            self.assertEqual(send.call_count, 2)

    def test_error_classification_and_redaction(self):
        with patch.object(gemini.genai, "Client") as client, patch.dict("os.environ", {"GEMINI_MAX_RETRIES":"0"}):
            send = client.return_value.__enter__.return_value.models.generate_content
            for code, kind, retryable in [(401, "authorization", False), (404, "model_unavailable", False),
                                           (429, "rate_limit", True), (408, "timeout", True),
                                           (None, "timeout", True), ("private-key", "provider", False)]:
                log = []
                error = RuntimeError("private-key") if code else httpx.ReadTimeout("private-key")
                error.code = code
                send.side_effect = error
                with self.subTest(code=code), ai.run_context("private-key", "gemini-test", log.append):
                    with self.assertRaises(ai.ModelRequestError) as raised:
                        ai.respond(ai.Turn(ai.Purpose.FEEDBACK, "prompt", None))
                    self.assertEqual((raised.exception.kind, raised.exception.retryable), (kind, retryable))
                    self.assertNotIn("private-key", str(log) + str(raised.exception))

    def test_simultaneous_dashboard_contexts_and_cleanup(self):
        barrier = Barrier(2)

        def evaluate(item_id, plan):
            barrier.wait(timeout=5)
            self.assertIs(ai.provider(), plan)
            self.assertEqual(ai.run_model.get(), "gemini-" + item_id)
            self.assertEqual(gemini.configured_key(), "private-" + item_id)
            raise ai.ModelRequestError("Interrupted")

        def worker(name):
            with ai.using_provider(ScriptedProvider()) as fake, self.assertRaises(ai.ModelRequestError):
                server.evaluate_with_key(name, fake, "private-" + name, "gemini-" + name)
            self.assertIs(ai.provider(), gemini.GEMINI)
            for var in (ai.run_key, ai.run_model, ai.status_callback):
                self.assertIsNone(var.get())

        with patch.object(server, "evaluate_run", evaluate), ThreadPoolExecutor(2) as pool:
            list(pool.map(worker, ("one", "two")))

    def test_cli_override_restored_on_interruption(self):
        with ai.model_override("gemini-original"), patch("sys.argv", ["explore", "--model", "gemini-other"]), \
                patch.object(cli, "_run", side_effect=RuntimeError), ai.using_provider(ScriptedProvider()):
            with self.assertRaises(RuntimeError):
                cli.main()
            self.assertEqual(ai.run_model.get(), "gemini-original")

    def journey(self, runner, scripted, interrupt=False):
        """Run both real orchestration paths with identical synthetic browser signals."""
        with ExitStack() as stack:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            stack.enter_context(redirect_stdout(StringIO()))
            for module in (cli, db):
                stack.enter_context(patch.object(module, "ROOT", root))
            (root / "personas").mkdir()
            (root / "personas/first_time_user.json").write_text('{"name":"Visitor","goal":"Find details"}')
            flows = root / "flows.json"
            flows.write_text('{"flows":[]}')
            stack.enter_context(patch.object(runner, "sync_playwright"))
            stack.enter_context(patch.object(runner, "observe", return_value=(VIEW, {})))
            stack.enter_context(patch.object(runner, "capture_step", side_effect=RuntimeError("capture unavailable")))
            def execute(*args, on_dispatch):
                on_dispatch()
                return "executed"
            stack.enter_context(patch.object(runner, "execute", execute))
            stack.enter_context(ai.run_context("synthetic-private-key", "gemini-fixture", Mock()))
            client = stack.enter_context(patch.object(gemini.genai, "Client"))
            replies = [CLICK, {"action":"click"}] if interrupt else [CLICK, STOP, FEEDBACK]
            if scripted:
                fake = stack.enter_context(ai.using_provider(ScriptedProvider(*replies)))
            else:
                send = client.return_value.__enter__.return_value.models.generate_content
                send.side_effect = [SimpleNamespace(text=json.dumps(row)) for row in replies]
            if runner is cli:
                stack.enter_context(patch("sys.argv", ["explore", "--url", VIEW["url"], "--flows", str(flows)]))
                cli.main()
            else:
                live.run_live("fixture", dict(persona={"name":"Visitor"}, instructions="Find details",
                              cases=[], url=VIEW["url"], project_id=None, persona_id="visitor", max_actions=3), Mock())
            folder = next((root / "results").glob("exploration_*"))
            report = db.read(folder / "report.json")
            history = db.read(folder / "history.json")
            self.assertNotIn("synthetic-private-key", json.dumps([report, history]))
            self.assertEqual(report["provider"], "fixture" if scripted else "gemini")
            expected = ["executed"] if interrupt else ["executed", "agent_stopped"]
            self.assertEqual([row["result"] for row in history], expected)
            if interrupt:
                self.assertEqual(report["execution_status"], "partial")
                self.assertEqual(report["review_disposition"], "invalid_response")
            if scripted:
                client.assert_not_called()
                prompts = [turn.prompt for turn in fake.turns]
            else:
                prompts = [call.kwargs["contents"] for call in send.call_args_list]
            self.assertEqual(len(prompts), len(replies))
            return prompts, [row["decision"] for row in history], {
                k: report[k] for k in ("task_outcome", "execution_status", "review_status", "persona_feedback")}

    def test_runner_parity(self):
        for runner in (cli, live):
            for interrupt in (False, True):
                with self.subTest(runner=runner.__name__, interrupt=interrupt):
                    self.assertEqual(self.journey(runner, True, interrupt), self.journey(runner, False, interrupt))
