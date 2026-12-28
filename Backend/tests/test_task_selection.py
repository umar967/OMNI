import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from Backend.app import storage
from Backend.app.server import app
from Backend.capabilities import prioritize, REQUIREMENTS
from Backend.persona_engine.resolver import resolve_persona
from Backend.task_library import generate
from Backend.task_selection import FAMILIES, rank_for_persona
from Backend.tests.test_accounts import engineer_session


def preset(name):
    return json.loads((storage.DEFAULT_ROOT / 'personas' / (name + '.json')).read_text(encoding='utf8'))


class TaskSelectionTests(unittest.TestCase):
    def test_profile_parity_and_task_integrity(self):
        self.assertEqual(set(FAMILIES), set(REQUIREMENTS))
        for name in ('first_time_user', 'power_user', 'older_user', 'low_tech_user',
                     'male_beginner_shopper', 'female_experienced_shopper',
                     'keyboard_only_user', 'low_vision_user', 'mobile_user'):
            original = preset(name)
            custom = resolve_persona(original).persona.model_dump()
            custom['provenance']['origin'] = 'custom'
            custom['profile']['name'] = 'Other visitor'
            for brief in ('Test shopping for oils', 'Test travel for Lahore', 'Test video for cricket'):
                library = generate(brief)
                ordered = rank_for_persona(library, original)
                self.assertEqual(ordered['suggestions'], rank_for_persona(library, custom)['suggestions'])
                self.assertEqual(ordered['selection']['supported'],
                                 name not in ('keyboard_only_user', 'low_vision_user', 'mobile_user'))
                self.assertCountEqual(library['suggestions'], [
                    {k:v for k,v in row.items() if k != 'persona_reasons'} for row in ordered['suggestions']])

    def test_evidence_before_preferences(self):
        library = generate('Test shopping')
        def first(name, **signals):
            ranked = rank_for_persona(prioritize(library, dict(signals=signals)), preset(name))
            return ranked['suggestions'][0]['id']
        self.assertEqual(first('first_time_user'), 'shopping.discover')
        self.assertEqual(first('power_user'), 'shopping.discover')
        self.assertEqual(rank_for_persona(library, preset('power_user'))['suggestions'][0]['id'], 'shopping.compare')
        self.assertEqual(first('first_time_user', same_currency_options=1), 'shopping.compare')
        self.assertEqual(first('power_user', priced_products=1), 'shopping.discover')

    def test_custom_navigation_and_explicit_scope(self):
        p = resolve_persona(preset('first_time_user')).persona.model_dump()
        nav = p['profile']['navigation']
        for key, value, expected in [('strategy','browse_first','browse'), ('strategy','search_first','discover'),
                                     ('filtering','prefer','filter'), ('filtering','avoid','discover')]:
            nav[key] = value
            choices = rank_for_persona(generate('Test shopping'), p)['suggestions']
            self.assertEqual(choices[0]['id'], 'shopping.' + expected)
        narrow = rank_for_persona(generate('Test product comparison for laptops'), p)
        self.assertEqual([s['id'] for s in narrow['suggestions']], ['shopping.compare'])
        direct = generate('Add 3 oils to the cart')
        self.assertEqual(rank_for_persona(direct, p), direct)

    def test_local_reranking(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(storage,'ROOT',Path(tmp)):
            engineer_session(self)
            client = TestClient(app, headers={'X-OMNI-Client':'workspace'})
            storage.save_persona('visitor', preset('first_time_user'))
            body = dict(objective='Test shopping', persona_id='visitor', observed_signals=['same_currency_options'])
            with patch('Backend.capabilities.inspect_site') as scan:
                result = client.post('/api/tasks/suggest', json=body).json()
                scan.assert_not_called()
            self.assertNotIn('inspection', result)
            self.assertEqual(result['suggestions'][0]['id'], 'shopping.compare')
            self.assertEqual(client.post('/api/tasks/suggest', json=dict(body, persona_id='missing')).status_code, 404)
            self.assertEqual(client.post('/api/tasks/suggest', json=dict(body, observed_signals=['fake'])).status_code, 422)
