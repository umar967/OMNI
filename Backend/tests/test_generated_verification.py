"""Synthetic negative checks plus real Chrome sampling. No provider access."""
import json
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from Backend.generated_verification import build, proof, sample
from Backend.explore_website import observe, release
from Backend.persona_engine.session import PerceptionSession
from Backend.persona_engine.resolver import resolve_persona
from Backend.objectives import assess_report
from Backend.persona_engine.perception_v1 import project_history
from Backend.research.m9_sites import PAGES, STYLE
from Backend.task_library import generate, VERSION

BASE = 'https://stage.test'


def report(brief, template):
    task = next(s['instructions'] for s in generate(brief)['suggestions'] if s['id']==template)
    spec = build(dict(id=template,objective=brief), task)
    return dict(url=BASE,task=task,task_contract=dict(description=task),
                library_source=dict(version=VERSION,id=template),generated_verification=spec)


def row(before, after, label, action, lines=()):
    def view(s):
        text = [s['heading'],*s['details'],*lines]
        for o in s['offers']:
            text.extend([o['name'],o['price']])
        return dict(url=s['url'],visible_text='\n'.join(text))
    b,a = view(before),view(after)
    b['controls'] = [dict(id=3,name=label,target_snapshot=dict(semantic=dict(href=action)))]
    return dict(step=1,before=b,after=a,model_before=b,model_after=a,contract_before=before,
                contract_after=after,action_status='executed',result='executed',dispatch_state='acknowledged',
                screenshots=dict(before='a.png',after='b.png'),target_label=label,permitted_target_ids=[3],
                decision=dict(action='click',target=3,reason='Task complete'))


def page(title, url=BASE, items=(), **extra):
    return dict(url=url, heading=title, offers=[dict(name=n,price=p,selected=i==0)
                for i,(n,p) in enumerate(items)],complete=True,details=[],**extra)


class ContractTests(unittest.TestCase):
    def test_offline_and_explicit_precedence(self):
        with patch('socket.socket',side_effect=AssertionError('network')):
            for brief in ('Test shopping','Test travel','Test video','Test help center'):
                for choice in generate(brief)['suggestions']:
                    pick = dict(id=choice['id'],objective=brief)
                    spec = build(pick,choice['instructions'])
                    self.assertIn(spec['mode'], ('manual','automatic'))
                    self.assertEqual(build(pick,choice['instructions'],True)['mode'],'explicit')
                    self.assertIsNone(build(pick,'Replace the goal'))

    def setUp(self):
        self.report = report('Test shopping for boots','shopping.compare')
        self.before = page('Boots',items=[('River boots','$30'),('Stone boots','$60')])
        self.after = page('River boots',BASE+'/river')
        self.after['details'] = ['Price $30']
        self.click = row(self.before,self.after,'View product',BASE+'/river')

    def test_replay_and_prompt_isolation(self):
        assess_report(self.report,[self.click])
        self.assertEqual(self.report['task_outcome'],'verified_complete')
        self.assertEqual(self.report['outcome_verification']['evidence'][0]['steps'],[1])
        self.assertNotIn('contract_before',json.dumps(project_history([self.click])))
        self.click['model_after'] = {}
        assess_report(self.report,[self.click])
        self.assertEqual(self.report['task_outcome'],'unknown')

    def test_single_frame_contract_uses_both_page_states(self):
        click = dict(self.click, capture_policy='after_only',screenshots={'after':'step-1-after.png'})
        self.assertTrue(proof(self.report,[click]))
        click.update(screenshots={},evidence_errors={'after_screenshot':'TimeoutError'})
        self.assertTrue(proof(self.report,[click]))
        for key in ('contract_before','contract_after','model_after'):
            self.assertIsNone(proof(self.report,[dict(click,**{key:None})]))

    def test_incomplete_or_mismatched_context(self):
        for key,value in [('permitted_target_ids',[]),('contract_after',None),('screenshots',{}),
                          ('action_status','blocked'),('dispatch_state','started'),('after',{}),
                          ('target_label','Other'),('step',2)]:
            self.assertIsNone(proof(self.report,[dict(self.click,**{key:value})]),key)
        self.report['task'] = 'Test something else'
        self.assertIsNone(proof(self.report,[self.click]))

    def test_wrong_item_price_currency_or_destination(self):
        for price in ('USD 60','€60','$10','$30','', '$60 or $50'):
            self.before['offers'][1]['price'] = price
            self.assertIsNone(proof(self.report,[row(self.before,self.after,'Open',self.after['url'])]))
        self.before['offers'][1]['price'] = '$60'
        for after in (dict(self.after,heading='Other boots'),dict(self.after,details=['$40']),
                      dict(self.after,url=BASE),dict(self.after,url='https://else.test/item')):
            self.assertIsNone(proof(self.report,[row(self.before,after,'Open',after['url'])]))

    def test_custom_literal_and_endpoint_priority(self):
        from Backend.app.server import resolve_plan
        task = 'Check the price of River boots'
        plan = dict(method='live', instructions=task, url=BASE, persona={'name':'Visitor'})
        resolve_plan(plan)
        plan.update(task=task,task_contract=plan['task_definition']['contract'])
        self.assertTrue(proof(plan,[self.click]))
        self.assertIsNone(build(None,task,True))
        for suffix in (' under $25',' and add to cart',' below 30',' or shoes'):
            self.assertIsNone(build(None,task+suffix))
        other = task.replace('River boots','boots')
        plan.update(task=other,task_contract={'description':other},generated_verification=build(None,other))
        self.assertIsNone(proof(plan,[self.click]))

    def test_dialog_requires_new_matching_visible_detail(self):
        r = report('Test shopping for boots','shopping.discover')
        modal = dict(self.after,url=BASE,dialog=True)
        partial = dict(self.before,complete=False,heading='')
        def check(before,after):
            return proof(r,[row(before,after,'River boots',None)])
        self.assertTrue(check(partial,modal))
        self.assertIsNone(check(dict(partial,dialog=True),modal))
        for change in (dict(heading='Other boots'),dict(dialog=False),dict(busy=True),
                       dict(details=['Shipping $30']),dict(details=['$30','$60']),dict(details=[])):
            self.assertIsNone(check(partial,dict(modal,**change)))
        self.assertIsNone(proof(self.report,[row(partial,modal,'River boots',None)]))

    def test_price_cannot_be_inferred_from_unrelated_money(self):
        for text in ('Delivery $30','Discount $30','Shipping · $30','Deposit $30','Saved $30'):
            after = dict(self.after,details=[text])
            self.assertIsNone(proof(self.report,[row(self.before,after,'Open',after['url'])]))

    def test_filter_needs_actual_subset_and_confirmation(self):
        r = report('Test shopping for boots','shopping.filter')
        after = page('Boots',items=[('River boots','$30')])
        label = 'Price range under $50'
        def check(result):
            return proof(r,[row(self.before,result,label,None)])
        self.assertIsNone(check(after))
        after['details'] = ['Under $50 applied']
        self.assertTrue(check(after))
        self.assertIsNone(check(dict(after,offers=self.before['offers'])))
        self.assertIsNone(check(dict(after,complete=False)))

    def test_chrome_inline_cart_and_video(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='chrome',headless=True)
            tab = browser.new_page()
            perception = PerceptionSession(resolve_persona({'name':'Visitor'}),'provisional_pilot_v1')
            clip = """<h1>Garden tour</h1><video muted></video>
            <button onclick="document.querySelector('video').play()">Play</button>
            <script>const c=document.createElement('canvas'),v=document.querySelector('video');
            v.srcObject=c.captureStream(15);setInterval(()=>c.getContext('2d').fillRect(0,0,20,20),50)</script>"""
            tab.route('**/*',lambda route:route.fulfill(content_type='text/html; charset=utf-8',body=STYLE+(
                clip if route.request.url.endswith('/clip') else PAGES['/inline'])))
            for path,brief,template,label in [
                ('/inline','Test shopping cart for packs','shopping.cart','Add to cart'),
                ('/clip','Test video playback for Garden','entertainment.play','Play')]:
                r = report(brief,template)
                tab.goto(BASE+path)
                r['url'] = tab.url
                target = tab.query_selector('button')
                def read(handle=None):
                    view, handles = observe(tab)
                    release(handles)
                    permitted = perception.perceive(view).model_observation
                    return sample(tab,r['generated_verification'],permitted,handle)
                before = read(target)
                target.click()
                tab.wait_for_timeout(350)
                after = read()
                def check():
                    return proof(r,[row(before,after,label,None,['Your cart is empty','1'])])
                self.assertTrue(check(),(before,after))
                if path=='/inline':
                    after['cart']['quantity']='2'
                else:
                    after['playback']['end']=after['playback']['start']
                self.assertIsNone(check())
            browser.close()
