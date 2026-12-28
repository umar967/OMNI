import json
import unittest
from unittest.mock import patch

from Backend.research import benchmark_m7 as study


class BenchmarkTests(unittest.TestCase):
    def test_broadened_topics_are_distinct_from_verbatim_tasks(self):
        # Exploratory examples only. Never pass rewritten briefs into split scoring.
        for topic in ('used Tesla cars', 'Lexus cars', 'T-shirts', 'Durban'):
            travel = topic == 'Durban'
            library = study.generate(('Test travel for ' if travel else 'Test shopping for ') + topic)
            first = [study.rank_for_persona(library, p)['suggestions'][0] for _,p in study.profiles()]
            self.assertTrue(all(topic in row['instructions'] for row in first))
            self.assertEqual([row['id'].split('.')[1] for row in first],
                             ['discover','compare','discover','browse',
                              'discover' if travel else 'filter','discover'])

    def test_reproduce_controlled_without_network(self):
        with patch('socket.socket', side_effect=AssertionError('unexpected network')):
            results = study.controlled(dict(study.profiles()))
        saved = json.loads((study.ROOT/'benchmark_m7.json').read_text(encoding='utf8'))
        self.assertEqual(results, saved['controlled'])
        self.assertEqual(results['totals']['repeatable'], results['trials'])
        self.assertEqual(results['trials'], 72)
        self.assertGreater(results['totals']['changed'], 0)
        self.assertEqual(len(results['cases']), len(study.CASES))

    def test_no_private_instructions_in_results(self):
        row = dict(domain='Travel', website='fixture', confirmed_task='Find PRIVATE_MARKER',
                   annotation_id='2cdee3d3-example')
        results = study.score([row], dict(study.profiles()), True)
        self.assertNotIn('PRIVATE_MARKER', json.dumps(results))
        self.assertEqual(results['counts']['preserved'], 6)
        self.assertTrue(results['labels']['2cdee3d3']['hit'])

    def test_stored_denominators(self):
        saved = json.loads((study.ROOT/'benchmark_m7.json').read_text(encoding='utf8'))
        self.assertEqual(saved['profiles'], list(dict(study.profiles())))
        for split, total, excluded in zip(('validation','test_website'),(16,177),saved['excluded']):
            counts = saved[split]['counts']
            self.assertEqual(counts['tasks'] + excluded, total)
            self.assertEqual(counts['repeatable'], counts['tasks'] * len(saved['profiles']))
            self.assertEqual(sum(g['tasks'] for g in saved[split]['domains'].values()), counts['tasks'])
