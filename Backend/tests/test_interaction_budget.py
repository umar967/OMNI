import unittest
from unittest.mock import patch

from Backend.interaction_budget import InteractionBudget, BudgetExpired


class BudgetTests(unittest.TestCase):
    def test_progress_does_not_complete_multi_product_task(self):
        task = 'Search for tea and add the most expensive version to the cart'
        report = {'task':task, 'url':'https://store.test/'}
        budget = InteractionBudget(task, 20, [], mode='adaptive')
        rows, log = [], []
        for step in budget.steps(rows, log.append):
            before = {'url':report['url'] if step == 1 else f'https://store.test/product/{step-1}',
                      'visible_text':'Products'}
            row = dict(step=step, decision={'action':'click'}, result='executed', before=before,
                       after={'url':f'https://store.test/product/{step}'})
            rows.append(row)
            budget.observe(row)
            budget.ledger(report, rows)
        summary = budget.snapshot(rows, 'partial')
        self.assertEqual(summary['outcome'], 'Stopped — Resource Limit Reached')
        self.assertIn('Identify the most expensive version', summary['remaining'])
        self.assertGreater(summary['extension_count'], 0)

    def test_plans_use_stage_costs(self):
        def estimate(task):
            return InteractionBudget(task, 60, [], mode='adaptive').initial
        self.assertLess(estimate('Search for tea'), estimate('Search for tea and add the most expensive version to the cart'))
        self.assertGreater(estimate('Play Garden tour'), estimate('Open the website'))

    def test_cycles_survive_extensions(self):
        rows, logs = [], []
        budget = InteractionBudget('Open the website', 20, rows, mode='adaptive')
        budget.remaining = ['Inspect products']
        for step in budget.steps(rows, logs.append):
            row = dict(result='executed', before={'url':str(step%2)}, after={'url':str((step+1)%2)})
            rows.append(row)
            budget.observe(row)
        self.assertEqual(len(rows),5)
        self.assertTrue(logs)
        self.assertIn('without a new observed state',budget.reason)

    def test_deadline_prevents_dispatch(self):
        with patch('Backend.interaction_budget.time.monotonic',return_value=0):
            budget = InteractionBudget('Search for tea', 10, [])
        with patch('Backend.interaction_budget.time.monotonic',return_value=budget.seconds+1):
            with self.assertRaises(BudgetExpired):
                budget.check_time()
            self.assertEqual(list(budget.steps([], print)),[])
        self.assertEqual(budget.snapshot([], 'partial')['outcome'],'Stopped — Resource Limit Reached')

    def test_verified_completion_at_different_dispatch_counts(self):
        for finish in (5, 15, 24, 26, 36):
            rows, logs = [], []
            budget = InteractionBudget('Search for tea', 25, rows)
            budget.objectives = [{'expected':'Search for tea'}]
            budget.remaining = ['Search for tea']
            for step in budget.steps(rows, logs.append):
                row = dict(step=step, result='executed', dispatch_state='acknowledged', after={'url':str(step)})
                rows.append(row)
                budget.observe(row)
                if step == finish:
                    budget.remaining = []
            self.assertEqual(len(rows), finish)
            self.assertEqual(len(logs), (finish-16)//10 if finish > 25 else 0)
