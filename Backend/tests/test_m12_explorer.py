import unittest

from Backend.research.benchmark_m12 import choose, Explorer


class TestLocalExplorer(unittest.TestCase):
    def test_task_changes_choice_under_reordering(self):
        controls = [dict(id=80,name='Open details'),dict(id=21,name='Filter by range')]
        for order in (controls,controls[::-1]):
            self.assertEqual(choose(dict(task='Find a jacket'),order,[])['id'],80)
            self.assertEqual(choose(dict(task='Filter by price range'),order,[])['id'],21)

    def test_preferences_break_ties(self):
        controls = [dict(id=45,name='Open search'),dict(id=8,name='Open catalog')]
        for preference, expected in [('search',45),('catalog',8)]:
            persona = dict(task='Find a jacket',behavior_preferences=[preference])
            self.assertEqual(choose(persona,controls,[])['id'],expected)

    def test_withhold_ambiguous_disabled_repeated_or_unrequested(self):
        persona = dict(task='View details')
        control = dict(id=81,name='View details')
        for controls in [[control,dict(control,id=90)], [dict(control,enabled=False)],
                         [dict(id=3,name='Add to cart')], [dict(id=4,name='Open checkout')], []]:
            self.assertIsNone(choose(persona, controls, []))
        self.assertIsNone(choose(persona,[control],['View details']))

    def test_private_context_alarm(self):
        actor = Explorer()
        actor(contents='M9_PRIVATE\nPERSONA: {"task":"Browse"}\nCURRENT VIEWPORT: {"controls":[]}')
        self.assertTrue(actor.errors)
