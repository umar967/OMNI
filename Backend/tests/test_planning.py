import unittest

from Backend.app.schemas import CaseInput
from Backend.planning import build_cases, case_results, update_cases


class PlanningTests(unittest.TestCase):
    person = dict(name='Visitor', technical_skill='basic', criteria=['Search feedback', 'Cart quantity'])

    def test_episode_task_is_separate_from_evidence_checks(self):
        task = 'play first episode of mere pass tum ho'
        cases = build_cases(task, self.person, 'live')
        self.assertTrue(all(task not in c['title'] and task not in c['expected'] for c in cases))
        check = cases[1]
        self.assertEqual(check['title'], 'Episode identity and playback')
        objective = dict(id='objective-2', expected=task, status='Completed', actual='Playing', steps=[2])
        report = dict(objective_report=dict(objectives=[objective]))
        self.assertEqual(case_results([check], report)[0]['status'], 'Passed')
        legacy = dict(check, title=task)
        del legacy['objective_text']
        self.assertEqual(case_results([legacy], report)[0]['status'], 'Passed')
        objective['expected'] = 'Play another show'
        self.assertEqual(case_results([check], report)[0]['status'], 'Unverified')

    def test_shopping_and_persona(self):
        task = 'Search for oil and add 2 oils and 1 soap to the cart'
        cases = build_cases(task, self.person, 'live')
        expert = build_cases(task, dict(self.person, technical_skill='advanced'), 'live')
        self.assertEqual([c.get('objective_id') for c in cases[:-2]],
                         [f'objective-{n}' for n in range(1, 7)])
        self.assertIn('2 × oils', cases[3]['title'])
        self.assertIn('1 × soap', cases[5]['title'])
        self.assertEqual([c['title'] for c in cases[:-2]], [c['title'] for c in expert[:-2]])
        self.assertIn('Efficiency', expert[-2]['title'])
        self.assertIn('Discoverability', cases[-2]['title'])

    def test_evidence_binding(self):
        cases = build_cases('Play the final', self.person, 'live')
        self.assertIn('playback', cases[1]['evidence'])
        cases[0]['selected'] = False
        report = dict(objective_report=dict(objectives=[dict(id='objective-2', expected='Play the final',
                                                          actual='Playing', status='Completed', steps=[4])]))
        edits = [CaseInput(**c) for c in cases]
        result = case_results(update_cases(cases, edits), report)
        self.assertEqual([c['status'] for c in result], ['Passed', 'Unverified', 'Unverified'])
        self.assertEqual(result[0]['steps'], [4])
        edits[1].expected = 'Entire video viewed'
        self.assertEqual(case_results(update_cases(cases, edits), report)[0]['status'], 'Unverified')
        with self.assertRaises(ValueError):
            update_cases(cases, edits + edits)

    def test_image_cannot_prove_actions(self):
        cases = build_cases('Create an account', self.person, 'screenshot')
        self.assertIn('password', cases[1]['expected'])
        self.assertTrue(all(c['status'] == 'Unverified' for c in case_results(cases, {})))

    def test_calculator_requires_display(self):
        cases = build_cases('7 * 8', self.person, 'mobile')
        report = dict(taps=list('7×8='))
        self.assertEqual(case_results(cases, report)[1]['status'], 'Unverified')
        for value, status in [('56', 'Passed'), ('55', 'Failed')]:
            self.assertEqual(case_results(cases, dict(report, display=value))[1]['status'], status)
