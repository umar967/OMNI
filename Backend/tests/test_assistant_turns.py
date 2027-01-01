import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from fastapi import HTTPException
from Backend.app.assistant_turns import Assistant, find, cancel
from Backend.agents.reasoning import ModelRequestError, Turn, Purpose


class AssistantTests(unittest.TestCase):
    def test_isolation_and_replay(self):
        channel = Assistant("owner", lambda: True, 2)
        channel.bind("a","run")
        self.addCleanup(channel.close)
        for workspace,owner in [("b","owner"),("a","other")]:
            with self.assertRaises(HTTPException):
                find(workspace,"run",owner)
        with ThreadPoolExecutor(1) as pool:
            pending = pool.submit(channel.respond,Turn(Purpose.FEEDBACK,"prompt",None))
            for _ in range(100):
                if channel.read():
                    break
                time.sleep(.005)
            reply = {"persona_feedback":{}}
            self.assertEqual(channel.submit(1,reply),channel.submit(1,reply))
            self.assertEqual(pending.result().data,reply)
            with self.assertRaises(HTTPException):
                channel.submit(1,{"other":1})
            self.assertIsNone(channel.read())
        cancel("a","run")
        with self.assertRaises(HTTPException):
            find("a","run","owner")

    def test_timeout_revocation_and_analysis_denial(self):
        for active, timeout, purpose in [(True,.001,Purpose.DECISION),(False,1,Purpose.DECISION),
                                         (True,1,Purpose.ANALYSIS)]:
            channel = Assistant("owner",lambda:active,timeout)
            with self.assertRaises(ModelRequestError):
                channel.respond(Turn(purpose,"prompt",None))
            self.assertIsNone(channel.read())
