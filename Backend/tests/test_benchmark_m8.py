import unittest
from unittest.mock import patch

from Backend.research import benchmark_m8 as study
from Backend.objective_interpreter import interpret
from Backend.task_library import generate, generate_v1
from Backend.task_selection import rank_for_persona
from Backend.capabilities import prioritize
from Backend.objectives import stages


class PlanningRegressionTests(unittest.TestCase):
    def test_cart_word_order_and_constraints(self):
        task = 'Please add to my basket two red towels under $15'
        result = interpret(task)
        goal = result['goals'][0]
        self.assertEqual(result['original'], task)
        self.assertEqual(goal['intent'], 'add_to_cart')
        self.assertEqual(goal['constraints']['items'][0]['quantity'], 2)
        self.assertEqual(goal['constraints']['price'][0]['amount'], '15')
        self.assertEqual(goal['constraints']['color'], ['red'])
        self.assertTrue(goal['review'])
        self.assertNotIn('quantity', [k for k,_,_ in stages(task)])
        self.assertIn(('quantity','Confirm 2 × towels in the cart',('towels',2)),
                      list(stages('Add to the cart 2 towels')))

    def test_rental_dates_are_not_cities(self):
        goal = interpret('Hire a car in New York from August 8 to August 15')['goals'][0]
        self.assertEqual(goal['intent'], 'booking')
        self.assertEqual(goal['constraints'], dict(date=['August 8','August 15'],location=['New York']))
        self.assertTrue(goal['review'])

    def test_booking_and_party(self):
        first, second = interpret('Retrieve my reservation and get two tickets in Lisbon next weekend')['goals']
        self.assertEqual((first['intent'],second['intent'],second['depends_on']),('lookup','booking',1))
        self.assertTrue(first['review'] and second['review'])
        self.assertEqual(second['constraints'], dict(location=['Lisbon'],date=['next weekend'],party=['two tickets']))
        route = interpret('Find flights from Oslo to Paris for 2 adults and 1 infant on May 28')['goals'][0]
        self.assertEqual(route['constraints'],dict(origin='Oslo',destination='Paris',party=['2 adults','1 infant'],date=['May 28']))

    def test_negation_and_quoted_actions(self):
        for text in ('Do not get two tickets','Never add to the cart two oils'):
            self.assertEqual(interpret(text)['goals'][0]['intent'],'boundary')
        self.assertEqual(len(interpret('Find "Cars and Rent a Room"')['goals']),1)
        self.assertEqual(interpret('Check in online')['goals'][0]['intent'],'account')
        self.assertEqual(interpret('Show me screenings near 10001')['goals'][0]['intent'],'search')

    def test_hidden_and_known_signals(self):
        people = dict(study.old.profiles())
        library = generate('Test shopping')
        hidden = prioritize(library,dict(signals={'navigation':1}))
        result = rank_for_persona(hidden,people['power_user'])
        self.assertTrue(result['selection']['unconfirmed'])
        self.assertEqual(result['suggestions'][0]['id'],'shopping.discover')
        self.assertEqual(rank_for_persona(library,people['low_tech_user'])['suggestions'][0]['id'],'shopping.details')
        exact = prioritize(generate('Test product comparison'),dict(signals={}))
        self.assertEqual([s['id'] for s in rank_for_persona(exact, people['browser'])['suggestions']],['shopping.compare'])

    def test_pooled_support_and_versioned_wording(self):
        self.assertFalse(generate_v1('Test help center')['suggestions'])
        self.assertEqual(generate('Test help center')['sample_size'],84)
        self.assertFalse(generate('Test help center for refunds under $15')['suggestions'])
        def browse(generator):
            return next(s['instructions'] for s in generator('Test shopping')['suggestions'] if s['id']=='shopping.browse')
        self.assertIn('regularly',browse(generate_v1))
        self.assertNotIn('regularly',browse(generate))
        from Backend.app.server import resolve_plan
        saved = dict(method='live', instructions=browse(generate_v1),
                     url='https://fixture.test', persona={'name':'Visitor'},
                     preconditions=['A product collection'], library_source={'version':'task-library-1'},
                     library_selection=dict(objective='Test shopping', id='shopping.browse'))
        resolve_plan(saved)
        self.assertEqual(saved['library_source']['version'],'task-library-1')

    def test_exclude_leakage(self):
        prior = dict(annotation_id='a',confirmed_task='Find Shoes')
        duplicate = dict(annotation_id='b',confirmed_task=' Find  SHOES ')
        self.assertEqual(list(study.fresh_rows([duplicate],[prior])),[])
        with self.assertRaises(ValueError):
            list(study.fresh_rows([prior],[prior]))

    def test_no_provider_needed(self):
        people = dict(study.old.profiles())
        with patch('socket.socket', side_effect=AssertionError('network')):
            first = study.first_choices(people,generate,rank_for_persona)
            self.assertEqual(first,study.first_choices(people,generate,rank_for_persona))
            self.assertEqual(len(set(first[study.BRIEFS[0]].values())),5)
