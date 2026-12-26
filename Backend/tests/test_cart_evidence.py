import unittest
from Backend.objectives import objective_report
from Backend.task_outcomes import attach_verification, evaluate_sample
from Backend.tests.test_task_outcomes import contract, sample


class CartEvidenceTests(unittest.TestCase):
    def run_cart(self, final, baseline=True):
        task = 'Add 3 Lamps and 2 Oils to the cart'
        c = contract('cart_items', requested_items={'Lamps':3,'Oils':2})
        c.description = task
        def inspect(counts):
            rows = [dict(name=k,quantity=str(v),visible=True) for k,v in counts.items()]
            return evaluate_sample(c,sample(rows=rows,empty=not rows),step=1,final=True)
        end = inspect(final)
        row = dict(step=1,before={'url':c.endpoint.expected_url,'visible_text':'Cart'},
                   decision={'action':'click','target':1}, target_label='Add to cart',
                   action_status='executed', dispatch_state='acknowledged',cart_after=end.model_dump(),
                   screenshots={}, evidence_errors={'after_screenshot':'TimeoutError'})
        if baseline:
            row['cart_before'] = inspect({}).model_dump()
        report = dict(task=task,url=c.endpoint.expected_url)
        attach_verification(report,c,end)
        return objective_report(report,[row])

    def test_complete_without_screenshots(self):
        result=self.run_cart({'Lamps':3,'Oils':2})
        self.assertEqual(result['executive_status'],'TASK COMPLETED')
        self.assertTrue(all(o['verification_status']=='VERIFIED' for o in result['objectives']))

    def test_cart_without_confirmed_add(self):
        self.assertEqual(self.run_cart({'Lamps':3,'Oils':2},False)['executive_status'],'COMPLETION UNVERIFIED')

    def test_missing_and_wrong_quantity(self):
        for counts in ({'Lamps':3}, {'Lamps':3,'Oils':1}):
            result=self.run_cart(counts)
            self.assertEqual(result['executive_status'],'TASK NOT COMPLETED')
            self.assertEqual(result['objectives'][-1]['verification_status'],'FAILED')

    def test_ready_detail_requires_exact_identity(self):
        c = contract('product_detail', details_selector='.description')
        c.description = 'Open Arc Lamp'
        report = dict(task=c.description, url=c.endpoint.expected_url)
        row = dict(step=1, before=dict(url=c.endpoint.expected_url,visible_text='Product'))
        attach_verification(report,c,evaluate_sample(c,sample(detail_visible=True),step=1,final=True))
        self.assertEqual(objective_report(report,[row])['executive_status'],'TASK COMPLETED')
        wrong = sample(detail_visible=True,rows=[dict(visible=True,name='Other lamp',quantity=None)])
        attach_verification(report,c,evaluate_sample(c,wrong,step=1,final=True))
        self.assertEqual(objective_report(report,[row])['executive_status'],'TASK NOT COMPLETED')

    def test_homepage_name_and_details_do_not_verify_detail_page(self):
        c = contract('product_detail', expected_url='https://shop.test/', details_selector='.description')
        result = evaluate_sample(c, sample(url=c.endpoint.expected_url,detail_visible=True),final=True)
        self.assertNotEqual(result.task_outcome,'verified_complete')
