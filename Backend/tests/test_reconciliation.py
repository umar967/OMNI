from copy import deepcopy
import unittest

from Backend.objectives import objective_report
from Backend.task_outcomes import attach_verification, evaluate_sample
from Backend.tests.test_task_outcomes import contract, sample


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.c = contract()
        self.c.description = 'Add Arc Lamp to the cart'
        self.report = dict(task=self.c.description,url='https://shop.test/lamp')
        self.row = dict(step=1,action_status='executed',dispatch_state='acknowledged',
                        decision=dict(action='click',target=2),target_label='Add to cart',
                        before=dict(url=self.report['url'],visible_text='Arc Lamp',
                                    controls=[dict(id=2,name='Add to cart')]),
                        after=dict(url=self.c.endpoint.expected_url,visible_text='Arc Lamp\nCart updated'),
                        cart_after=evaluate_sample(self.c,sample(cart_update=True),step=1).model_dump())
        attach_verification(self.report,self.c,evaluate_sample(self.c,sample(),step=1,final=True))

    def test_transition(self):
        result = objective_report(self.report,[self.row])
        self.assertEqual(result['executive_status'],'TASK COMPLETED')
        self.assertEqual(result['objectives'][1]['steps'],[1])
        self.assertIn('prior quantity',result['objectives'][1]['actual'])

    def test_withhold_unconfirmed(self):
        for changes in [dict(dispatch_state='unknown'),dict(action_status='blocked'),
                        dict(cart_before=self.row['cart_after']),dict(after={}),
                        dict(cart_after=evaluate_sample(self.c,sample(),step=1).model_dump()),
                        dict(cart_after=evaluate_sample(self.c,sample(cart_update=True),step=2).model_dump())]:
            result=objective_report(self.report,[self.row | changes])
            self.assertNotEqual(result['executive_status'],'TASK COMPLETED')

    def test_wrong_final_state(self):
        for name,qty in [('Other','1'),('Arc Lamp','2')]:
            wrong=sample(rows=[dict(name=name,quantity=qty,visible=True)])
            attach_verification(self.report,self.c,evaluate_sample(self.c,wrong,step=1,final=True))
            self.assertEqual(objective_report(self.report,[self.row])['executive_status'],'TASK NOT COMPLETED')

    def test_unrelated_objective_not_inferred(self):
        report=deepcopy(self.report)
        report['task']='Choose one of the lamps and add it to the cart.'
        self.assertNotEqual(objective_report(report,[self.row])['executive_status'],'TASK COMPLETED')

    def test_generated_choice_requires_navigation_and_matching_product(self):
        self.c.description = 'Choose one of the backpacks and add it to the cart.'
        self.c.endpoint.product_name = 'Trail Pack'
        start = dict(url='https://shop.test/catalog',visible_text='Trail Pack')
        self.report.update(task=self.c.description,url=start['url'],generated_verification=dict(
            mode='explicit',template='shopping.cart',topic='backpacks'))
        state = sample(cart_update=True,rows=[dict(visible=True,name='Trail Pack',quantity='1')])
        self.row['before']['visible_text'] = 'Trail Pack'
        self.row['after']['visible_text'] = 'Trail Pack\nCart updated'
        self.row.update(step=2,cart_after=evaluate_sample(self.c,state,step=2).model_dump())
        attach_verification(self.report,self.c,evaluate_sample(self.c,state,step=2,final=True))
        nav = dict(step=1,before=start,after=self.row['before'],decision=dict(action='click'),
                   action_status='executed',dispatch_state='acknowledged')
        result = objective_report(self.report,[nav,self.row])
        self.assertEqual(result['executive_status'],'TASK COMPLETED')
        self.assertEqual(result['objectives'][1]['steps'],[1,2])
        start['visible_text'] = 'Other item'
        self.assertEqual(objective_report(self.report,[nav,self.row])['executive_status'],'COMPLETION UNVERIFIED')
