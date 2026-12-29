"""In-memory transport checks. Run with the MCP interpreter, no server required."""
import unittest
from unittest.mock import patch

import httpx
from mcp.server.fastmcp.exceptions import ToolError

import server


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.status = 200
        self.client = server.Session()
        self.client.http.close()
        self.client.http = httpx.Client(base_url='http://127.0.0.1:8000/api/',
                                        transport=httpx.MockTransport(self.handle))
        self.addCleanup(self.client.http.close)
        self.addCleanup(self.client.clear)
        self.prompt = self.enterContext(patch.object(server.desktop,'key',return_value='test-only-key'))

    def handle(self, request):
        self.requests.append(request)
        return httpx.Response(self.status,json={'detail':'private upstream details'},
                              headers={'Location':'https://outside.invalid/'})

    def test_key_only_at_dispatch_and_expires(self):
        self.client.request('runs',{},dispatch=True)
        self.client.request('reports')
        self.client.request('runs',{},dispatch=True)
        self.assertEqual(self.prompt.call_count,1)
        self.assertEqual([r.headers.get('x-omni-gemini-key') for r in self.requests],
                         ['test-only-key',None,'test-only-key'])
        self.assertNotIn(b'test-only-key',self.requests[0].content)
        self.client.expires = 0
        self.client.request('runs',{},dispatch=True)
        self.assertEqual(self.prompt.call_count,2)
        self.assertRaises(ToolError,self.client.request,'reports',{},dispatch=True)

    def test_session_rejected(self):
        self.client.http.cookies.set('omni_session','fixture')
        self.status = 401
        self.assertRaises(ToolError,self.client.request,'runs',{},dispatch=True)
        self.assertIsNone(self.client.secret)
        self.assertFalse(self.client.http.cookies)

    def test_no_redirect_no_retry_no_error_echo(self):
        for status in (307,429,503):
            self.status=status
            with self.assertRaises(ToolError) as caught:
                self.client.request('runs',{},dispatch=True)
            self.assertNotIn('private upstream',str(caught.exception))
            self.assertNotIn('test-only-key',str(caught.exception))
        self.assertEqual(len(self.requests),3)
        self.assertEqual(self.prompt.call_count,1)

    def test_cancelled_input_never_dispatches(self):
        self.prompt.return_value = None
        self.assertRaises(ToolError,self.client.request,'runs',{},dispatch=True)
        self.assertFalse(self.requests)


if __name__=='__main__':
    unittest.main()
