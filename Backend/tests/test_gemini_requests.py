"""No network or real sleeps: verify request bounds and quota handling."""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import httpx
from Backend.agents.gemini_requests import generate_json, GeminiRequestError


class APIError(Exception):
    def __init__(self, code, message='', headers=None):
        super().__init__(message)
        self.code = code
        self.response = SimpleNamespace(headers=headers or {})


class GeminiRequestTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'GEMINI_API_KEY':'test',
            'GEMINI_ACTION_TIMEOUT_SECONDS':'30', 'GEMINI_REVIEW_TIMEOUT_SECONDS':'60',
            'GEMINI_MAX_RETRIES':'1', 'GEMINI_REQUEST_SPACING_SECONDS':'15'})
        self.env.start()
        self.client_patch = patch('Backend.agents.gemini_requests.genai.Client')
        self.factory = self.client_patch.start()
        self.client = MagicMock()
        self.factory.return_value.__enter__.return_value = self.client
        self.sleep_patch = patch('Backend.agents.gemini_requests.time.sleep')
        self.sleep = self.sleep_patch.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.client_patch.stop)
        self.addCleanup(self.sleep_patch.stop)

    def test_verify_accepts_opaque_keys_and_sanitizes_failures(self):
        from Backend.agents.gemini_requests import verify_access
        key = 'fixture.+/=' * 60
        verify_access(key, 'gemini-fixture')
        self.assertEqual(self.factory.call_args.kwargs['api_key'], key)
        self.client.models.get.assert_called_once_with(model='gemini-fixture')
        self.client.models.generate_content.assert_not_called()
        for exc, expected in [(APIError(400, 'API_KEY_INVALID '+key), 'denied access'),
                              (APIError(403, key), 'denied access'), (APIError(404,key), 'model not found'),
                              (APIError(429,key), 'quota exceeded'), (httpx.ConnectError(key), 'Network failure')]:
            self.client.models.get.side_effect = exc
            with self.assertRaisesRegex(GeminiRequestError, expected) as error:
                verify_access(key, 'gemini-fixture')
            self.assertNotIn(key, str(error.exception))

    def test_success_has_no_spacing_and_disables_sdk_retries(self):
        self.client.models.generate_content.return_value = SimpleNamespace(text='{"action":"stop"}')
        self.assertEqual(generate_json('prompt', decision=True)['action'], 'stop')
        options = self.factory.call_args.kwargs['http_options']
        self.assertEqual(options.timeout, 30000)
        self.assertEqual(options.retry_options.attempts, 1)
        self.sleep.assert_not_called()

    def test_invalid_key_error_omits_sdk_details_and_does_not_retry(self):
        secret = 'private-fixture-token'
        self.client.models.generate_content.side_effect = APIError(400, 'API_KEY_INVALID ' + secret)
        with patch('builtins.print') as log, self.assertRaisesRegex(GeminiRequestError, 'Check the API key') as error:
            generate_json('test')
        self.assertNotIn(secret, str(error.exception))
        self.assertNotIn(secret, str(log.call_args_list))
        self.assertEqual(self.client.models.generate_content.call_count, 1)

    def test_cli_stops_before_browser_when_key_missing(self):
        from Backend import explore_website as cli
        with patch.dict(os.environ, {'GEMINI_API_KEY':''}), patch.object(cli, 'load_dotenv'), \
             patch('sys.argv', ['explore']), patch.object(cli, 'sync_playwright') as browser:
            with self.assertRaises(SystemExit):
                cli.main()
            browser.assert_not_called()

    def test_worker_releases_key_and_model_after_failure(self):
        from Backend.app.server import evaluate_with_key
        from Backend.agents.gemini_requests import run_key, run_model
        def fail(*_):
            self.assertEqual(run_key.get(), 'fixture-token')
            self.assertEqual(run_model.get(), 'gemini-fixture')
            raise RuntimeError('interrupted')
        with patch('Backend.app.server.evaluate_run', side_effect=fail), self.assertRaises(RuntimeError):
            evaluate_with_key('id', {}, 'fixture-token', 'gemini-fixture')
        self.assertIsNone(run_key.get())
        self.assertIsNone(run_model.get())

    def test_transient_failure_retries_once_and_recovers(self):
        self.client.models.generate_content.side_effect = [APIError(503), SimpleNamespace(text='{}')]
        self.assertEqual(generate_json('prompt'), {})
        self.assertTrue(2 <= self.sleep.call_args.args[0] <= 3)
        self.assertEqual(self.factory.call_args.kwargs['http_options'].timeout, 60000)

    def test_repeated_service_failure_logs_four_attempts_with_bounded_backoff(self):
        from Backend.agents.gemini_requests import GeminiTemporaryError
        for code in (500, 502, 503, 504):
            self.client.models.generate_content.side_effect = APIError(code, 'private-value')
            self.sleep.reset_mock()
            with patch.dict(os.environ, {'GEMINI_MAX_RETRIES':'99','GEMINI_MAX_ATTEMPTS':'1'}), patch(
                'Backend.agents.gemini_requests.notify') as log, self.assertRaisesRegex(GeminiTemporaryError, '4 attempts'):
                generate_json('decision', decision=True)
            delays = [call.args[0] for call in self.sleep.call_args_list]
            self.assertEqual(len(delays), 3)
            for base, delay in zip((2,4,8), delays):
                self.assertTrue(base <= delay <= base * 1.5)
            messages = [c.args[0] for c in log.call_args_list]
            self.assertEqual(sum('failed:' in message for message in messages), 4)
            self.assertNotIn('private-value', str(messages))

    def test_service_retry_after_http_date(self):
        self.client.models.generate_content.side_effect = [
            APIError(503, headers={'Retry-After':'Thu, 01 Jan 1970 00:00:08 GMT'}), SimpleNamespace(text='{}')]
        with patch('Backend.agents.gemini_requests.time.time', return_value=0):
            generate_json('prompt')
        self.sleep.assert_called_once_with(8)

    def test_timeout_stops_after_two_attempts(self):
        self.client.models.generate_content.side_effect = httpx.ReadTimeout('private request data')
        with self.assertRaisesRegex(GeminiRequestError, 'timed out.*after 2 attempts'):
            generate_json('prompt')
        self.assertEqual(self.client.models.generate_content.call_count, 2)
        self.assertTrue(2 <= self.sleep.call_args.args[0] <= 3)

    def test_execution_rejects_unavailable_model_separately_from_authentication(self):
        for code, message in [(404, 'Choose a model'), (401, 'access denied')]:
            self.client.models.generate_content.side_effect = APIError(code, 'sensitive fixture')
            with self.assertRaisesRegex(GeminiRequestError, message) as error:
                generate_json('test', decision=True)
            self.assertNotIn('sensitive fixture', str(error.exception))
        self.sleep.assert_not_called()

    def test_pilot_limit_has_no_paid_fallback(self):
        self.client.models.generate_content.side_effect = APIError(429, '')
        with patch.dict('os.environ', OMNI_MANAGED_AI='1'):
            with self.assertRaisesRegex(GeminiRequestError, 'free limit.*try again later'):
                generate_json('prompt')
        self.assertEqual(self.client.models.generate_content.call_count, 1)

    def test_long_or_unknown_quota_wait_stops_immediately(self):
        for message in ('retryDelay: 60s', ''):
            with self.subTest(message=message):
                self.client.models.generate_content.reset_mock()
                self.client.models.generate_content.side_effect = APIError(429, message)
                with self.assertRaisesRegex(GeminiRequestError, 'quota reached'):
                    generate_json('prompt')
                self.assertEqual(self.client.models.generate_content.call_count, 1)
        self.sleep.assert_not_called()

    def test_short_retry_after_is_respected(self):
        self.client.models.generate_content.side_effect = [APIError(429, headers={'retry-after':'5'}), SimpleNamespace(text='{}')]
        self.assertEqual(generate_json('prompt'), {})
        self.sleep.assert_called_once_with(5)

    def test_permanent_error_and_invalid_json_do_not_retry_or_expose_details(self):
        for outcome in (APIError(403, 'secret'), SimpleNamespace(text='not JSON')):
            self.client.models.generate_content.reset_mock()
            self.client.models.generate_content.side_effect = None
            if isinstance(outcome, Exception):
                self.client.models.generate_content.side_effect = outcome
            else:
                self.client.models.generate_content.return_value = outcome
            with self.assertRaises(GeminiRequestError) as error:
                generate_json('prompt')
            expected = 'provider_failure' if isinstance(outcome, APIError) else 'invalid_response'
            self.assertEqual(getattr(error.exception, 'review_disposition', 'provider_failure'), expected)
            self.assertNotIn('secret', str(error.exception))
            self.assertEqual(self.client.models.generate_content.call_count, 1)
        self.sleep.assert_not_called()
