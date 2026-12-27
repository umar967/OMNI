"""Local task generation, provenance and the ordinary plan boundary."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from Backend.app import storage
from Backend.app.server import app
from Backend.objective_interpreter import interpret
from Backend.task_library import generate, PATTERNS
from Backend.tests.test_accounts import engineer_session


class TaskLibraryTests(unittest.TestCase):
    def test_generation_needs_no_network_or_third_party_packages(self):
        code = """
import json, sys
def audit(event, args):
    if event.startswith('socket.'):
        raise AssertionError(event)
sys.addaudithook(audit)
from Backend.task_library import generate
print(json.dumps(generate('Test shopping for beard oils')))
"""
        raw = subprocess.check_output([sys.executable, '-S', '-c', code],
                                      cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(json.loads(raw), generate('Test shopping for beard oils'))

    def test_pattern_support_changes_selection(self):
        result = generate('Test the shopping experience')
        self.assertEqual(result['sample_size'], 14)
        self.assertEqual(result['suggestions'][0]['support'], 6)
        with patch.dict(PATTERNS['domains']['Shopping'], {'intent:search':0,'intent:browse':9}):
            ids = [s['id'] for s in generate('Test shopping')['suggestions']]
            self.assertEqual(ids[0], 'shopping.browse')
            self.assertNotIn('shopping.discover', ids)

    def test_domain_coverage_and_relevance(self):
        for brief, domain, term, count in [
            ('Evaluate shopping for beard oils', 'Shopping', 'beard oils', 7),
            ('Test video for cricket', 'Entertainment', 'cricket', 6),
            ('Test travel for Lahore', 'Travel', 'Lahore', 5),
            ('Test flight search for Lahore', 'Travel', 'Lahore', 3),
            ('Test video playback for cricket', 'Entertainment', 'cricket', 2),
            ('Test product comparison for laptops', 'Shopping', 'laptops', 1),
        ]:
            with self.subTest(brief=brief):
                result = generate(brief)
                self.assertEqual(result['domain'], domain)
                choices = result['suggestions']
                self.assertEqual(len(set(c['instructions'] for c in choices)), count)
                for c in choices:
                    self.assertIn(term, c['instructions'])
                    self.assertTrue(c['preconditions'])
                    self.assertGreater(c['support'], 0)
                    for goal in interpret(c['instructions'])['goals']:
                        self.assertNotIn(goal['intent'], ('other','purchase','booking','account','form_entry'))
        self.assertFalse(any('cart' in c['id'] for c in generate('Test product discovery')['suggestions']))

    def test_ambiguous_specific_and_constrained_briefs(self):
        for text in ['Add 3 oils to the cart', 'Test shopping for headphones under $50',
                     'Test shopping without adding to cart', 'Test shopping for oils and pay',
                     'Test flight search for Karachi next Friday', 'Test shopping for <script>',
                     'Test video for cricket 2023', 'Test my site', 'Test shopping for shoes or boots']:
            with self.subTest(text=text):
                self.assertEqual(generate(text)['objective'], text)
                self.assertFalse(generate(text)['suggestions'])
        for method in ('mobile','screenshot'):
            self.assertFalse(generate('Test shopping', method)['suggestions'])
        with self.assertRaises(ValueError):
            generate(' ')

    def test_selection_is_rebuilt_server_side_and_custom_has_same_rules(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(storage,'ROOT',Path(tmp)):
            engineer_session(self)
            client = TestClient(app, headers={'X-OMNI-Client':'workspace'})
            storage.save_persona('visitor', {'name':'Visitor', 'criteria':['PRIVATE_CRITERION']})
            text = 'Test product comparison for laptops'
            result = client.post('/api/tasks/suggest',json={'objective':text}).json()
            choice = result['suggestions'][0]
            self.assertFalse(storage.records('plans'))
            body = dict(persona_id='visitor',url='https://shop.test/',method='live',
                        instructions=choice['instructions'],library_selection={'objective':text,'id':choice['id']})
            self.assertEqual(client.post('/api/plans',json=dict(body,instructions='Other')).status_code,422)
            self.assertEqual(client.post('/api/plans',json=dict(body,preconditions=['Override'])).status_code,422)
            plan = client.post('/api/plans',json=body).json()
            self.assertEqual(plan['library_source']['support'],3)
            self.assertNotIn('PRIVATE_CRITERION',plan['instructions'])
            del body['library_selection']
            other = client.post('/api/plans',json=dict(body,preconditions=choice['preconditions'])).json()
            self.assertEqual(plan['task_definition'],other['task_definition'])
            self.assertEqual(plan['task_readiness'],other['task_readiness'])
            self.assertNotIn('library_source', other)
