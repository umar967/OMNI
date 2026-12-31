"""Integration tests use temporary data and a stubbed model; never call Gemini."""
import base64
import io
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from threading import BoundedSemaphore
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
from Backend.app import storage as db
from Backend.app.server import app, evaluate_run

WORKSPACE = Path(__file__).resolve().parents[1]
HEADERS = {'X-OMNI-Client':'workspace'}

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch('Backend.app.server.CAPACITY', BoundedSemaphore(3)))
        self.temp = tempfile.TemporaryDirectory()
        self.original = db.ROOT
        db.ROOT = Path(self.temp.name)
        for folder in ('personas','results','screenshots'):
            source = WORKSPACE/folder
            if folder == 'results':
                (db.ROOT / folder).mkdir()
                for fixture in ('older_user_report.json', 'first_time_user_report.json'):
                    shutil.copy2(source / fixture, db.ROOT / folder)
                continue
            shutil.copytree(source,db.ROOT/folder,ignore=shutil.ignore_patterns('exploration_*'))
        from Backend.tests.test_accounts import engineer_session
        engineer_session(self)
        self.client = TestClient(app)

    def tearDown(self):
        db.ROOT = self.original
        self.temp.cleanup()

    def post(self,path,data):
        headers = dict(HEADERS)
        if path == "/api/runs":
            headers["X-OMNI-Gemini-Key"] = "fixture-workspace"
        return self.client.post(path,json=data,headers=headers)

    def plan(self):
        return self.post('/api/plans',{'url':'http://127.0.0.1:5173/login?mode=signup','instructions':'Create an account','persona_id':'older_user','screenshot_id':'signup.png','mode':'UX'}).json()

    def test_existing_data_and_frontend(self):
        people = self.client.get('/api/personas').json()
        self.assertEqual({p['id'] for p in people},{p.stem for p in (WORKSPACE/'personas').glob('*.json')})
        reports = self.client.get('/api/reports').json()
        self.assertEqual(len(reports),2)
        self.assertTrue(all(r['imported'] for r in reports))
        self.assertTrue(all('score' not in r for r in reports))
        self.assertIn('src/app.js',self.client.get('/').text)
        self.assertEqual(self.client.get('/api/screenshots/signup.png').status_code,200)

    def test_compact_reports_cache_and_workspace_separation(self):
        url = '/api/reports?compact=true'
        first = self.client.get(url).json()
        self.assertEqual(len(first),2)
        with patch.object(db,'read',side_effect=AssertionError('cache miss')):
            self.assertEqual(first,self.client.get(url).json())
        item_id = first[0]['id']
        file = db.safe_file('results',item_id)
        db.write(file,dict(task='Edited',findings=[],private='not for list'))
        with patch.object(db,'read',wraps=db.read) as read:
            self.assertEqual(self.client.get('/api/reports/'+item_id).json()['task'],'Edited')
            read.assert_called_once_with(file)
        self.assertNotIn('not for list', self.client.get(url).text)
        self.assertIn('Edited', self.client.get(url).text)
        token = db.workspace.set('another')
        try:
            self.assertEqual(db.report_index(),[])
            db.write(db.safe_file('results',item_id),dict(task='Separate',findings=[]))
            self.assertEqual(db.report_index()[0]['task'],'Separate')
        finally:
            db.workspace.reset(token)
        self.assertNotIn('Separate',self.client.get(url).text)

    def test_poll_skips_unchanged_run_until_update(self):
        path = db.safe_file('runs','pilot')
        db.write(path,dict(status='queued'))
        url = '/api/runs/pilot'
        revision = self.client.get(url).json()['revision']
        with patch.object(db,'read',side_effect=AssertionError('unchanged file read')):
            self.assertEqual(self.client.get(url,params={'since':revision}).json(),{'unchanged':True})
        db.write(path,dict(status='completed'))
        self.assertEqual(self.client.get(url,params={'since':revision}).json()['status'],'completed')

    def test_queue_full_and_expired(self):
        from Backend.app import server
        plan = self.plan()
        with patch.object(server,'CAPACITY',BoundedSemaphore(0)):
            self.assertEqual(self.post('/api/runs',{'plan_id':plan['id']}).status_code,429)
            self.assertFalse(db.records('runs'))
        with patch.object(server.EXECUTOR,'submit') as submit:
            run=self.post('/api/runs',{'plan_id':plan['id']}).json()
        self.assertNotIn('fixture-workspace',str(run))
        invoke,job,*args = submit.call_args.args
        with patch.object(server,'evaluate_with_key') as evaluate:
            invoke(job,*args[:-1],args[-1]-301)
            evaluate.assert_not_called()
        self.assertEqual(self.client.get('/api/runs/'+run['id']).json()['status'],'failed')

    def test_queue_isolated_across_engineers_and_cancelled_before_execution(self):
        from Backend.app import server
        plan = self.post('/api/plans',dict(method='live',url='https://example.com/',
                         instructions='Explore help',persona_id='older_user')).json()
        payload = {'plan_id':plan['id']}
        with patch.object(server.EXECUTOR,'submit') as submit:
            first = self.post('/api/runs',payload).json()
            self.assertEqual(self.post('/api/runs',payload).status_code,409)
            self.assertEqual(self.post('/api/runs/'+first['id']+'/stop',{}).status_code,200)
            with patch.object(server.auth,'identify',return_value=dict(role='engineer',workspace='second')):
                self.assertEqual(self.client.get('/api/runs/'+first['id']).status_code,404)
                self.assertEqual(self.post('/api/runs',payload).status_code,404)
                db.seed_workspace('second')
                second_plan = self.post('/api/plans',dict(method='live',url='https://example.com/',
                                        instructions='Explore help',persona_id='older_user')).json()
                self.assertEqual(self.post('/api/runs',{'plan_id':second_plan['id']}).status_code,202)
        workspaces = []
        with patch.object(server,'evaluate_with_key',side_effect=lambda *args:workspaces.append(db.workspace.get())):
            for call in submit.call_args_list:
                invoke, *args = call.args
                invoke(*args)
        self.assertEqual(workspaces,['second'])
        self.assertIn('Cancelled',self.client.get('/api/runs/'+first['id']).json()['error'])

    def test_hosted_browser_consent_and_revalidation(self):
        with patch.dict(os.environ, OMNI_CONTAINER_PILOT='1', OMNI_PUBLIC_BROWSER='1', OMNI_PILOT_ORIGIN=''), \
                patch('Backend.public_browser.resolve',return_value='8.8.8.8') as resolve, \
                patch('Backend.app.server.EXECUTOR.submit') as submit:
            body=dict(url='https://example.org/',instructions='Find help',persona_id='older_user',method='live')
            plan = self.post('/api/plans',body).json()
            self.assertFalse(plan.get('review_only'))
            run = dict(plan_id=plan['id'])
            self.assertEqual(self.post('/api/runs',run).status_code,403)
            run['authorized'] = True
            resolve.side_effect = ValueError()
            self.assertEqual(self.post('/api/runs',run).status_code,403)
            submit.assert_not_called()
            resolve.side_effect = None
            self.assertEqual(self.post('/api/runs',run).status_code,202)

    def test_pilot_requires_explicit_staging_origin(self):
        with patch.dict(os.environ,OMNI_CONTAINER_PILOT='1',OMNI_PILOT_ORIGIN=''):
            body=dict(url='https://example.com/',instructions='Find help',persona_id='older_user',method='live')
            body['instructions'] = 'Play episode 1 of "RUTBA"'
            preview = self.post('/api/plans',body)
            self.assertEqual(preview.status_code,201)
            self.assertTrue(preview.json()['review_only'])
            self.assertTrue(preview.json()['cases'])
            self.assertEqual(preview.json()['instructions'],body['instructions'])
            run = {'plan_id':preview.json()['id']}
            self.assertEqual(self.post('/api/runs',run).status_code,403)
            os.environ['OMNI_PILOT_ORIGIN']='https://example.com'
            self.assertEqual(self.post('/api/runs',run).status_code,403)
            self.assertEqual(self.post('/api/plans',body).status_code,201)
            self.assertEqual(self.post('/api/plans',dict(body,url='https://other.test/')).status_code,403)

    def test_live_plan_without_screenshot_and_partial_report(self):
        body = {'url':'https://example.com/', 'instructions':'Find the help page',
                'persona_id':'older_user', 'method':'live', 'max_actions':3}
        response = self.post('/api/plans', body)
        self.assertEqual(response.status_code, 201)
        plan = response.json()
        self.assertIsNone(plan['screenshot_id'])
        with patch.dict(os.environ, {'GEMINI_API_KEY':'test'}), patch('Backend.app.server.EXECUTOR.submit'):
            run = self.post('/api/runs', {'plan_id':plan['id']}).json()
            with patch('Backend.app.live.sync_playwright', side_effect=RuntimeError('browser unavailable')):
                evaluate_run(run['id'], plan)
        saved = self.client.get('/api/runs/' + run['id']).json()
        self.assertEqual(saved['status'], 'failed')
        report = self.client.get('/api/reports/' + saved['report_id']).json()
        self.assertEqual(report['kind'], 'exploration')
        self.assertEqual(report['task'], body['instructions'])
        self.assertEqual(report['case_results'][1]['title'], 'Search result relevance')
        self.assertFalse(any(c['status'] == 'Passed' for c in report['case_results']))
        self.assertEqual(report['actions_recorded'], 0)
        self.assertEqual(report['review_status'], 'unavailable')
        self.assertEqual(self.client.get('/api/reports/' + saved['report_id'] + '/evidence').json(), [])
        body['url'] = 'http://127.0.0.1:8000/'
        self.assertEqual(self.post('/api/plans', body).status_code, 400)
        body['max_actions'] = 1000
        self.assertEqual(self.post('/api/plans', body).status_code, 422)

    def test_live_quota_failure_preserves_steps_without_another_model_call(self):
        from Backend.app.live import run_live
        from Backend.agents.gemini_requests import GeminiRequestError
        from unittest.mock import MagicMock
        plan = self.post('/api/plans', dict(url='http://127.0.0.1:5173/', method='live',
                         persona_id='older_user', instructions='Find help', max_actions=3)).json()
        browser_api = MagicMock()
        state = {'url':plan['url'], 'visible_text':'Help', 'controls':[], 'scroll':{'y':0}}
        action = {'action':'scroll', 'target':-1, 'value':'down', 'reason':'Find help'}
        with patch('Backend.app.live.sync_playwright', return_value=browser_api), \
             patch('Backend.app.live.observe', return_value=(state, {})), \
             patch('Backend.app.live.capture_step', side_effect=RuntimeError('capture unavailable')), \
             patch('Backend.app.live.execute', return_value='executed'), \
             patch('Backend.app.live.explore_next', side_effect=[action, GeminiRequestError('Gemini quota reached.')]), \
             patch('Backend.app.live.review_run') as review:
            progress = MagicMock()
            run_live('quota_test', plan, progress)
        review.assert_not_called()
        report = db.read(db.directory('results')/'exploration_quota_test'/'report.json')
        self.assertEqual(report['actions_recorded'], 1)
        self.assertEqual(report['run_status'], 'failed')
        self.assertIn('quota', report['stop_reason'])
        self.assertEqual(len(db.report_evidence('exploration_quota_test')), 1)
        self.assertEqual(progress.call_args.kwargs['status'], 'failed')

    def test_create_edit_persona_and_project(self):
        body={'name':'Presentation visitor','goal':'Complete signup','criteria':['Readable text','Clear labels']}
        person=self.post('/api/personas',body).json()
        body['name']='Updated visitor'
        response=self.client.put('/api/personas/'+person['id'],json=body,headers=HEADERS)
        self.assertEqual(response.json()['name'],'Updated visitor')
        self.assertEqual(db.read(db.safe_file('personas',person['id']))['name'],'Updated visitor')
        project=self.post('/api/projects',{'name':'TestLab','url':'http://127.0.0.1:5173/'}).json()
        self.assertEqual(self.client.get('/api/projects').json()[0]['id'],project['id'])

    def test_plan_uses_persona_criteria_and_rejects_qa(self):
        plan=self.plan()
        self.assertEqual(len(plan['cases']),5)
        plan['cases'][0]['selected']=False
        plan['cases'][1]['title']='Edited criterion'
        saved=self.client.put('/api/plans/'+plan['id'],json={'cases':plan['cases']},headers=HEADERS).json()
        self.assertFalse(saved['cases'][0]['selected'])
        self.assertEqual(saved['cases'][1]['title'],'Edited criterion')
        self.assertEqual(saved['cases'][1]['verification'], 'Human review')
        bad={k:plan[k] for k in ('url','instructions','persona_id','screenshot_id')}
        bad['mode']='QA'
        self.assertEqual(self.post('/api/plans',bad).status_code,422)

    def test_run_persists_snapshot_findings_and_real_evidence_link(self):
        plan=self.plan()
        finding={'issue':'Low contrast','category':'Readability','severity':'Medium','explanation':'Hard to read','evidence':'Light text','recommendation':'Increase contrast'}
        with patch.dict(os.environ,{'GEMINI_API_KEY':'unit-test-placeholder'}),patch('Backend.app.server.EXECUTOR.submit'):
            run=self.post('/api/runs',{'plan_id':plan['id']}).json()
            self.assertEqual(run['status'],'queued')
            self.assertEqual(self.post('/api/runs',{'plan_id':plan['id']}).status_code,409)
            with patch('Backend.app.server.evaluate_ux',return_value={'persona':'Older / Low-Tech User','task':'Create an account','findings':[finding]}):
                evaluate_run(run['id'],run['plan'])
        saved=self.client.get('/api/runs/'+run['id']).json()
        self.assertEqual(saved['status'],'completed')
        report=self.client.get('/api/reports/'+saved['report_id']).json()
        self.assertEqual(report['findings'],[finding])
        self.assertEqual(report['screenshot_id'],'signup.png')
        self.assertEqual(report['persona_snapshot']['name'],'Older / Low-Tech User')
        self.assertNotIn('score',report)

    def test_missing_key_and_model_failure_are_not_mocked(self):
        plan=self.plan()
        with patch.dict(os.environ,{'GEMINI_API_KEY':'server-key-must-not-be-used'}):
            missing = self.client.post('/api/runs',json={'plan_id':plan['id']},headers=HEADERS)
            self.assertEqual(missing.status_code,400)
            self.assertIn('your Gemini API key',missing.text)
        with patch.dict(os.environ,{'GEMINI_API_KEY':'unit-test-placeholder'}),patch('Backend.app.server.EXECUTOR.submit'):
            run=self.post('/api/runs',{'plan_id':plan['id']}).json()
            with patch('Backend.app.server.evaluate_ux',side_effect=Exception('SDK failure')):
                evaluate_run(run['id'],run['plan'])
        self.assertEqual(self.client.get('/api/runs/'+run['id']).json()['status'],'failed')
        self.assertEqual(len(self.client.get('/api/reports').json()),2)

    def test_upload_validation_and_local_capture_guard(self):
        image=io.BytesIO();Image.new('RGB',(20,20)).save(image,format='PNG')
        response=self.post('/api/screenshots',{'name':'Test image','data':base64.b64encode(image.getvalue()).decode()})
        self.assertEqual(response.status_code,201)
        self.assertEqual(self.client.get(response.json()['url']).status_code,200)
        self.assertEqual(self.post('/api/screenshots',{'data':'not an image'}).status_code,400)
        self.assertEqual(self.post('/api/capture',{'url':'https://example.com'}).status_code,422)
        self.assertEqual(self.client.post('/api/personas',json={}).status_code,403)
        self.assertEqual(self.client.get('/api/personas',headers={'Host':'evil.example'}).status_code,403)
        self.assertEqual(self.post('/api/plans',{'url':'http://127.0.0.1:5173','instructions':'Review','persona_id':'../private','screenshot_id':'signup.png'}).status_code,400)

    def test_persona_updates_preserve_behavior_fields_in_shared_store(self):
        source=db.safe_file('personas','first_time_user')
        original=db.read(source)
        person=self.client.get('/api/personas').json()
        person=next(p for p in person if p['id']=='first_time_user')
        body={'name':person['name'],'technical_skill':'basic','goal':'Find a product','criteria':['Feedback']}
        response=self.client.put('/api/personas/first_time_user',json=body,headers=HEADERS)
        self.assertEqual(response.status_code,200)
        self.assertEqual(db.read(source)['goal'],'Find a product')
        self.assertEqual(db.read(source)['behavior_preferences'],original['behavior_preferences'])
        self.assertFalse((db.ROOT/'Backend'/'personas').exists())

    def test_saved_exploration_reports_include_safe_recorded_history(self):
        run=db.ROOT/'results'/'exploration_test_run'
        db.write(run/'report.json',{'persona':'First-Time User','actions_recorded':1,'review_status':'not_completed','findings':[]})
        db.write(run/'persona.json',{'name':'First-Time User','goal':'Explore the store'})
        db.write(run/'history.json',[{'step':1,'result':'executed','decision':{'action':'click','value':'private-input','reason':'Open products'},'before':{'url':'http://127.0.0.1:5173/','visible_text':'Discover','controls':[{'id':0,'name':'Discover','value':'private-input'}]},'after':{'url':'http://127.0.0.1:5173/products','visible_text':'Products','controls':[]},'observed_change':{'url':True}}])
        db.write(run/'browser_state.json',{'cookies':['private-cookie']})
        report=self.client.get('/api/reports/exploration_test_run').json()
        self.assertEqual(report['kind'],'exploration')
        self.assertEqual(report['url'],'http://127.0.0.1:5173/')
        self.assertEqual(report['review_status'],'not_completed')
        evidence=self.client.get('/api/reports/exploration_test_run/evidence')
        self.assertEqual(evidence.json()[0]['action'],'click')
        self.assertNotIn('private-input',evidence.text)
        self.assertNotIn('private-cookie',evidence.text)

    def test_interaction_screenshots_are_served_without_exposing_run_files(self):
        run = db.ROOT/'results'/'exploration_visual_test'
        db.write(run/'report.json', {'persona':'Visitor', 'findings':[]})
        db.write(run/'history.json', [{'step':1,'result':'executed',
                 'decision':{'action':'fill'}, 'target_label':'Full name',
                 'screenshots':{'before':'step-1-before.png','after':'step-1-after.png'}}])
        (run/'evidence').mkdir()
        Image.new('RGB', (40,30), 'white').save(run/'evidence'/'step-1-after.png')
        db.write(run/'browser_state.json', {'cookies':['private-cookie']})
        evidence = self.client.get('/api/reports/exploration_visual_test/evidence').json()[0]
        self.assertEqual(evidence['target_label'], 'Full name')
        self.assertNotIn('before', evidence['screenshots'])
        image = self.client.get(evidence['screenshots']['after'])
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image.headers['content-type'], 'image/png')
        self.assertEqual(self.client.get('/api/reports/exploration_visual_test/evidence/browser_state.json').status_code, 404)
        self.assertEqual(self.client.get('/api/reports/missing/evidence/step-1-after.png').status_code, 404)
        self.assertEqual(self.client.get('/api/reports/exploration_visual_test').json()['actions_executed'], 1)

if __name__=='__main__':
    unittest.main()
