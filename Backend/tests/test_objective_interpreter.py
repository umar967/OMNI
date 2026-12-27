"""Independent hand-authored regression examples, separate from Mind2Web."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from Backend.objective_interpreter import interpret
from Backend.objectives import objective_report, stages
from Backend.planning import build_cases
from Backend.task_engine import UniversalTask, resolve_task


class InterpreterTests(unittest.TestCase):
    def test_no_site_packages_or_network(self):
        code = """
import sys, json
def audit(event, args):
    if event.startswith('socket.'):
        raise AssertionError(event)
sys.addaudithook(audit)
from Backend.objective_interpreter import interpret
print(json.dumps(interpret('Please filter shoes by size 42 and sort by lowest price')))
"""
        result = subprocess.check_output([sys.executable, '-S', '-c', code],
                                         cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(json.loads(result), interpret('Please filter shoes by size 42 and sort by lowest price'))

    def test_compound_intents(self):
        examples = [
            ('Filter shoes by size 42 and sort by lowest price', ['filter','sort']),
            ('Find the return policy and check whether opened items qualify', ['search','lookup']),
            ('Open the pricing page and select the annual plan', ['detail','select']),
            ('Please look for a song, then play it', ['search','video']),
            ('Search for "Rock and Play" then watch the preview', ['search','video']),
            ('Buy a book and fill in an address', ['purchase','form_entry']),
            ('Browse jackets and add a coat to my wishlist', ['browse','save_list']),
            ('Book a room without paying', ['booking']),
            ('Compare the options and then choose one', ['compare_options','select']),
            ('Do not add an oil to the cart', ['boundary']),
            ('Reset my password', ['account']),
            ('Track my delivery', ['track']),
            ('Test the shopping experience', ['brief']),
            ('Reconcile the team roster', ['other']),
        ]
        for text, expected in examples:
            with self.subTest(text=text):
                result = interpret(text)
                self.assertEqual([g['intent'] for g in result['goals']], expected)
                self.assertEqual(result['original'], text)
                self.assertEqual(result, interpret(text))

    def test_slots_and_unresolved_item(self):
        text = 'Find the cheapest black headphones under Rs. 5,000 with Bluetooth 5.3 and add two to my cart.'
        first, second = interpret(text)['goals']
        self.assertEqual(first['constraints'], dict(price=[dict(text='under Rs. 5,000', operator='lt', amount='5000', unit='Rs.')], feature=['Bluetooth 5.3'],
                                                  color=['black'], ranking=['cheapest']))
        self.assertEqual(second['depends_on'], 1)
        self.assertEqual(second['constraints']['items'], [dict(product=None, quantity=2)])
        self.assertTrue(second['review'])
        self.assertNotIn('quantity', [kind for kind, _, _ in stages(text)])

    def test_price_and_duration(self):
        limits = interpret('Find flights under 5 hours and at most $350.50')['goals'][0]['constraints']
        self.assertEqual(limits['numeric_limit'][0]['amount'], '5')
        self.assertEqual(limits['price'][0]['operator'], 'lte')

    def test_travel(self):
        first, second = interpret('Compare flights from Lahore to Karachi next Friday and find the cheapest nonstop option')['goals']
        self.assertEqual(first['constraints'], dict(origin='Lahore', destination='Karachi', date=['next Friday']))
        self.assertEqual(second['constraints'], dict(feature=['nonstop'], ranking=['cheapest']))

    def test_cart_aliases_quantities_and_exclusions(self):
        text = 'Put two soaps and three oils in my shopping basket'
        self.assertEqual([s for k, _, s in stages(text) if k == 'quantity'], [('soaps', 2), ('oils', 3)])
        for text in ['Do not add soap to the cart', 'Add 0 soaps to the cart',
                     'Add it to the cart', 'Add soap to my watch list', 'Add an oil under $20 to the cart']:
            self.assertTrue(interpret(text)['needs_review'])
            self.assertFalse(any(k in {'cart','quantity','add','addition'} for k, _, _ in stages(text)))

    def test_no_success_for_new_families(self):
        task = 'Filter shoes by size 42 and sort by lowest price'
        report = dict(task=task, url='https://fixture.test')
        history = [dict(step=1, before=dict(url=report['url'], visible_text='shoes'),
                        decision=dict(action='stop', reason='Done'))]
        self.assertEqual(objective_report(report,history)['executive_status'], 'COMPLETION UNVERIFIED')
        self.assertEqual(len(objective_report(report,history,legacy=True)['objectives']), 2)
        self.assertEqual(len(objective_report(report,history)['objectives']), 3)
        checks = build_cases(task, {'name':'Visitor'}, 'live')
        self.assertEqual([c['verification'] for c in checks[1:3]], ['Human review']*2)

    def test_unknown_and_unsafe_require_review(self):
        for text in ['Reconcile the roster', 'Buy a phone', 'Find a hat or a cap', 'Do not pay', 'Test shopping']:
            task = UniversalTask(method='live', contract={'description': text})
            readiness = resolve_task(task, {'name':'Visitor'}, 'https://fixture.test')
            self.assertEqual(readiness.status, 'review_required')
        for text in ['', '  ', 'x'*10001]:
            with self.assertRaises(ValueError):
                interpret(text)
