import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from Backend.app import storage
from Backend.app.server import app
from Backend.capabilities import REQUIREMENTS, inspect_site, prioritize, validate_target
from Backend.task_library import generate
from Backend.tests.test_accounts import engineer_session


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.server.hits.append('POST')
        self.send_error(405)

    def do_GET(self):
        self.server.hits.append(self.path)
        if self.path == '/redirect':
            self.send_response(302)
            self.send_header('Location', self.server.external)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(self.server.html.encode())


class CapabilityTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, OMNI_PILOT_ORIGIN=''))

    def fixture(self, html):
        server = ThreadingHTTPServer(('127.0.0.1', 0), Fixture)
        server.html, server.hits = html, []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server, f'http://127.0.0.1:{server.server_port}'

    def test_local_chrome_read_only_counts_and_session(self):
        other, foreign = self.fixture('External')
        server, url = self.fixture(f'''
            <form><input type=search value="PRIVATE"><button>Filter by price</button></form>
            <article class=product-card><h3>SECRET_A</h3><span class=price>$20</span></article>
            <a href="/returns">Returns</a><button onclick="fetch('/clicked')">Add to cart</button>
            <button hidden>Sort</button><input disabled type=password>
            <div style="opacity:0"><video src="/movie"></video></div>
            <script>
            if (localStorage.seen || document.cookie) document.body.innerHTML = "Reused";
            localStorage.seen = '1'; document.cookie = 'seen=1';
            fetch('/write', {{method:'POST'}}).catch(()=>{{}});
            fetch('/redirect').catch(()=>{{}});
            fetch('{foreign}/blocked').catch(()=>{{}});
            setTimeout(()=>document.body.insertAdjacentHTML('beforeend',
              '<article class="product-card"><h3>SECRET_B</h3><span class="price">$25</span></article>'),100);
            </script>''')
        server.external = foreign + '/redirected'
        for _ in range(2):
            output = asyncio.run(inspect_site(url))
            self.assertEqual(output['signals']['same_currency_options'], 2)
            self.assertEqual(output['signals']['search'], 1)
            self.assertEqual(output['signals']['add_to_cart'], 1)
            self.assertFalse({'sort','login','video'} & output['signals'].keys())
            self.assertNotIn('SECRET', json.dumps(output))
            self.assertNotIn('PRIVATE', json.dumps(output))
            self.assertGreaterEqual(output['blocked'], 3)
        self.assertFalse(other.hits)
        self.assertNotIn('POST', server.hits)
        self.assertNotIn('/clicked', server.hits)

    def test_duplicate_hidden_and_mixed_prices(self):
        _, url = self.fixture('''
          <div class="product"><h2>Tea</h2><span class=price>$5</span></div>
          <div class="product"><h2>Tea</h2><span class=price>$6</span></div>
          <div class="product"><h2>Coffee</h2><span class=price>EUR 4</span></div>
          <div hidden class="product"><h2>Honey</h2><span class=price>$7</span></div>
          <input placeholder="From"><input placeholder="Destination"><input type=date>
          <video controls src="/video"></video><button disabled>Add to cart</button>''')
        signals = asyncio.run(inspect_site(url))['signals']
        self.assertEqual(signals['priced_products'], 2)
        self.assertNotIn('same_currency_options', signals)
        self.assertNotIn('add_to_cart', signals)
        self.assertTrue({'flight_search','date_input','video'} <= signals.keys())

    def test_document_redirect_is_blocked_without_exporting_target(self):
        other, foreign = self.fixture('Outside')
        server, url = self.fixture('Start')
        server.external = foreign + '/PRIVATE_REDIRECT'
        with self.assertRaisesRegex(RuntimeError, 'Inspection unavailable') as failure:
            asyncio.run(inspect_site(url + '/redirect'))
        self.assertFalse(other.hits)
        self.assertNotIn('PRIVATE_REDIRECT', str(failure.exception))

    def test_ranking_never_removes_or_rewrites_goals(self):
        seen = set()
        for domain in ['shopping','entertainment','travel','help center']:
            base = generate('Test ' + domain)
            seen.update(s['id'] for s in base['suggestions'])
            result = prioritize(base, {'signals': {'same_currency_options':2, 'add_to_cart':1}})
            if domain == 'shopping':
                self.assertEqual(result['suggestions'][0]['id'], 'shopping.compare')
                self.assertEqual(result['suggestions'][1]['evidence']['status'], 'partial')
            self.assertCountEqual([s['instructions'] for s in base['suggestions']],
                                  [s['instructions'] for s in result['suggestions']])
            self.assertTrue(all('evidence' not in s for s in base['suggestions']))
        self.assertEqual(seen, set(REQUIREMENTS))

    def test_denied_before_navigation(self):
        for url in ['http://localhost:8000/', 'http://[::1]:8000/', 'file:///tmp/',
                    'https://example.org\\@other.test/', 'http://user:pass@localhost/', 'http://169.254.169.254/']:
            with self.assertRaises(ValueError):
                validate_target(url)
        with tempfile.TemporaryDirectory() as root, patch.object(storage,'ROOT',Path(root)), \
                patch.dict(os.environ, OMNI_PILOT_ORIGIN='https://staging.test'), \
                patch('Backend.capabilities.inspect_site') as scan:
            engineer_session(self)
            client = TestClient(app, headers={'X-OMNI-Client':'workspace'})
            body = dict(url='https://other.test', objective='Test shopping')
            self.assertEqual(client.post('/api/tasks/inspect', json=body).status_code,422)
            self.assertEqual(client.post('/api/tasks/inspect', json=dict(body, authorized=True)).status_code,403)
            scan.assert_not_called()
