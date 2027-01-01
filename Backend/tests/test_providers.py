import unittest
from unittest.mock import patch
import httpx

from Backend.agents import reasoning as ai
from Backend.agents.providers import PROVIDERS
from Backend.app.schemas import RunInput


class ProviderTests(unittest.TestCase):
    def test_bound_destinations_and_usage(self):
        for name, model in [('openai','gpt-fixture'), ('anthropic','claude-fixture'),
                            ('deepseek','deepseek-fixture'), ('mistral','mistral-fixture')]:
            adapter = PROVIDERS[name]
            with self.subTest(name=name), ai.using_provider(adapter), ai.run_context('private', model, None), \
                    patch('httpx.post') as post:
                data = (dict(content=[dict(type='text',text='{}')],usage=dict(input_tokens=11))
                        if name=='anthropic' else dict(choices=[dict(message=dict(content='{}'))],usage=dict(prompt_tokens=11)))
                post.return_value = httpx.Response(200,json=data)
                reply = ai.respond(ai.Turn(ai.Purpose.FEEDBACK,'feedback',None))
                self.assertEqual(reply.input_tokens,11)
                self.assertEqual(post.call_args.args[0],adapter.endpoint)
                self.assertFalse(post.call_args.kwargs['follow_redirects'])
                self.assertNotIn('private',str(post.call_args.kwargs['json']))
                self.assertFalse(adapter.valid_model('gemini-invalid'))
                image = ai.Turn(ai.Purpose.SCREENSHOT,'test',None,ai.Image(b'x','image/png'))
                if adapter.vision:
                    ai.respond(image)
                    self.assertIn('eA==',str(post.call_args.kwargs['json']))
                else:
                    with self.assertRaises(ai.ModelRequestError):
                        ai.respond(image)
                    post.assert_called_once()

    def test_error_redaction_and_no_fallback(self):
        with self.assertRaises(ValueError):
            RunInput(plan_id='test',provider='https://example.invalid')
        with ai.using_provider(PROVIDERS['openai']), ai.run_context('secret','gpt-test',None), patch('httpx.post') as send:
            for status in (200,302,401,429,500):
                send.return_value = httpx.Response(status,text='secret')
                with self.assertRaises(ai.ModelRequestError) as raised:
                    ai.respond(ai.Turn(ai.Purpose.FEEDBACK,'test',None))
                self.assertNotIn('secret',str(raised.exception))
            self.assertEqual(send.call_count,5)
