"""Actual dashboard + FastAPI + worker + Chrome, with only the provider transport mocked."""
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
import uvicorn

from Backend.app import storage as db
from Backend.app.server import app


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type','text/html')
        self.end_headers()
        if self.path == '/' and getattr(self.server, 'first_inspection', False):
            self.server.first_inspection = False
            self.wfile.write(b'''<input type=search placeholder="PRIVATE_INSPECTION_MARKER">
                <script>localStorage.inspected = 'yes'; document.cookie = "inspected=yes"</script>''')
            return
        self.wfile.write(b'''<script>if (localStorage.inspected || document.cookie.includes("inspected"))
            document.write("PRIVATE_INSPECTION_MARKER")</script>''')
        self.wfile.write(b'<button type="button" onclick="this.textContent=\'Details open\'">Show details</button>')

    def log_message(self,*args):
        pass


class PilotTests(unittest.TestCase):
    def test_dashboard_journey(self):
        self.dashboard_journey(False)

    def test_managed_journey(self):
        self.dashboard_journey(True)

    def dashboard_journey(self, managed):
        with ExitStack() as stack:
            root=Path(stack.enter_context(tempfile.TemporaryDirectory()))
            shutil.copytree(db.DEFAULT_ROOT/'personas',root/'personas')
            stack.enter_context(patch.object(db,'ROOT',root))
            target=ThreadingHTTPServer(('127.0.0.1',0),Fixture)
            target.first_inspection = True
            threading.Thread(target=target.serve_forever,daemon=True).start()
            stack.callback(target.server_close)
            stack.callback(target.shutdown)
            url=f'http://127.0.0.1:{target.server_port}/'
            stack.enter_context(patch.dict(os.environ,dict(OMNI_PILOT_ORIGIN=url, OMNI_MODEL_PROVIDER='ollama',
                                                         OMNI_PERSONA_POLICY='neutral_passthrough', GEMINI_API_KEY='')))
            factory=stack.enter_context(patch('Backend.agents.gemini_requests.genai.Client'))
            responses=[dict(action='click',target=0,value='',reason='Open details',area='Details'),
                       dict(action='stop',target=-1,value='',reason='Details visible',area='Details'),
                       dict(findings=[],persona_feedback={})]
            replies = [SimpleNamespace(text=json.dumps(v)) for v in responses * 2]
            unavailable = RuntimeError('temporary service failure')
            unavailable.code = 503
            replies.insert(1, unavailable)  # Fail the decision following an executed click.
            factory.return_value.__enter__.return_value.models.generate_content.side_effect = replies
            sock=stack.enter_context(socket.socket())
            sock.bind(('127.0.0.1',0))
            port=sock.getsockname()[1]
            from Backend.tests.test_accounts import engineer_session
            engineer_session(self)
            key='fixture+key/pilot=374'
            if managed:
                secret=root/'pilot.key'
                secret.write_text(key)
                stack.enter_context(patch.dict(os.environ, OMNI_MANAGED_AI='1', OMNI_FREE_TIER_CONFIRMED='1',
                                             OMNI_PILOT_KEY_FILE=str(secret), GEMINI_MODEL='gemini-fixture-model'))
            leaked=[]
            checked=set()

            # Inspect JSON as the fixture sends it. Reading response.text() from
            # Playwright callbacks can race tab teardown and lose assertions.
            async def checked_app(scope, receive, send):
                if scope['type'] != 'http' or not scope['path'].startswith('/api/'):
                    return await app(scope, receive, send)
                body = None

                async def inspect(message):
                    nonlocal body
                    if message['type'] == 'http.response.start':
                        content_type = dict(message['headers']).get(b'content-type', b'')
                        if b'application/json' in content_type:
                            body = bytearray()
                    elif message['type'] == 'http.response.body' and body is not None:
                        body.extend(message.get('body', b''))
                        if not message.get('more_body'):
                            checked.add(scope['path'])
                            if key.encode() in body:
                                leaked.append('response')
                    await send(message)
                await app(scope, receive, inspect)

            api=uvicorn.Server(uvicorn.Config(checked_app,log_level='error'))
            thread=threading.Thread(target=api.run,kwargs={'sockets':[sock]},daemon=True)
            thread.start()
            stack.callback(thread.join,8)
            stack.callback(setattr,api,'should_exit',True)
            for _ in range(100):
                if api.started: break
                time.sleep(.05)
            self.assertTrue(api.started)
            pw=stack.enter_context(sync_playwright())
            browser=pw.chromium.launch(channel='chrome',headless=True)
            stack.callback(browser.close)
            page=browser.new_page()
            page.on('console',lambda msg: leaked.append('console') if key in msg.text else None)
            page.on('pageerror',lambda exc: leaked.append('pageerror') if key in str(exc) else None)
            page.set_default_timeout(12000)
            page.goto(f'http://127.0.0.1:{port}/#settings')
            page.locator('#ai-model').wait_for()
            self.assertEqual(page.locator('#ai-provider').count(),0)
            if managed:
                for selector in ['#ai-model','#provider-key','#remove-key','[data-form=provider] button.primary']:
                    self.assertTrue(page.locator(selector).is_disabled())
            else:
                page.fill('#ai-model','gpt-fixture')
                page.fill('#provider-key','temporary-test-key')
                page.get_by_text('Save configuration').click()
                page.locator('#remove-key:enabled').wait_for()

                self.assertEqual(page.input_value('#provider-key'),'')
                self.assertNotIn('temporary-test-key',page.evaluate('JSON.stringify(localStorage)+JSON.stringify(sessionStorage)'))
                page.locator('#ai-model').fill('gemini-fixture-model')
                page.context.grant_permissions(['clipboard-read','clipboard-write'], origin=f'http://127.0.0.1:{port}')
                page.evaluate("text => navigator.clipboard.writeText(text)", '  fixture+key/\r\n pilot=\t374  ')
                page.locator('#provider-key').press('Control+v')
                page.get_by_text('Save configuration').click()
                page.locator('#remove-key:enabled').wait_for()
            factory.assert_not_called()
            page.goto(f'http://127.0.0.1:{port}/#project-new')
            page.locator('#projname').fill('Pilot fixture')
            page.locator('#projurl').fill(url)
            page.get_by_text('Create project →',exact=True).click()
            page.get_by_text('Test this website',exact=False).click()
            page.locator('#instructions').fill('Test shopping for beard oils')
            page.locator('#persona').select_option('first_time_user')
            self.assertEqual(page.locator('#inspect-authorized').count(), 0)
            prompts = []
            def confirm_site(dialog):
                prompts.append(dialog.message)
                if len(prompts) == 2:
                    dialog.accept()
                else:
                    dialog.dismiss()
            page.on('dialog', confirm_site)
            self.assertEqual(page.locator('[data-action="inspect-tasks"],[data-action="suggest-tasks"]').count(), 0)
            inspect = page.get_by_text('Prepare review plan →')
            inspect.click()
            self.assertEqual(len(prompts), 1)
            with page.expect_request('**/api/tasks/inspect') as inspection:
                inspect.click()
            self.assertNotIn('x-omni-gemini-key', inspection.value.headers)
            page.locator('#planform').wait_for()
            self.assertEqual(db.records('plans')[0]['instructions'], 'Test shopping for beard oils')
            self.assertNotIn('specific task', page.locator('main').inner_text())
            page.get_by_text('Optional related tasks').click()
            page.get_by_text('Starting page signals').wait_for()
            first = page.locator('#task-suggestions [data-action="use-suggestion"]').first
            self.assertEqual(first.get_attribute('data-id'), 'shopping.discover')
            self.assertFalse(target.first_inspection)
            self.assertNotIn('PRIVATE_INSPECTION_MARKER', page.locator('main').inner_text())
            page.locator('[data-id="shopping.compare"]').click()
            page.locator('#instructions').wait_for()
            self.assertIn('beard oils', page.locator('#instructions').input_value())
            page.get_by_role('button', name='Restore brief').click()
            self.assertEqual(page.locator('#instructions').input_value(), 'Test shopping for beard oils')
            page.get_by_text('Prepare review plan →').click()
            page.get_by_text('Optional related tasks').click()
            page.locator('[data-id="shopping.compare"]').click()
            page.locator('#instructions').wait_for()
            page.get_by_text('Prepare review plan →').click()
            page.locator('#planform').wait_for()
            page.get_by_text('Two comparable items priced in the same currency', exact=True).wait_for()
            self.assertNotIn('persona-selection-', json.dumps(db.records('plans')))
            self.assertNotIn('persona_reasons', json.dumps(db.records('plans')))
            self.assertNotIn('page-signals-1', json.dumps(db.records('plans')))
            factory.assert_not_called()
            page.goto(f'http://127.0.0.1:{port}/#deck')
            page.locator('#target').fill(url)
            self.assertEqual(page.locator('#task-preset').count(), 0)
            page.locator('#instructions').fill('Test shopping for beard oils')
            page.locator('#persona').select_option('first_time_user')
            with page.expect_response('**/api/tasks/inspect'):
                inspect.click()
            page.locator('#planform').wait_for()
            page.goto(f'http://127.0.0.1:{port}/#deck')
            page.locator('#instructions').fill('Play episode 1 of "RUTBA"')
            page.locator('#persona').select_option('first_time_user')
            self.assertEqual(len(prompts), 2)
            page.locator('#target').fill('https://different.example.invalid/')
            inspect.click()
            self.assertIn('https://different.example.invalid', prompts[2])
            page.remove_listener('dialog', confirm_site)
            page.locator('#target').fill(url)
            page.locator('#instructions').fill('Open the product details')
            page.locator('#persona').select_option('first_time_user')
            page.get_by_text('Prepare review plan →').click()
            page.locator('#planform').wait_for()
            page.get_by_text('Task readiness', exact=False).wait_for()
            page.locator('#planform textarea').first.fill('PRIVATE_DEVELOPER_CHECK')
            plan_url = page.url
            for number in range(2):
                if number:
                    page.goto(plan_url)
                page.locator('#planform').wait_for()
                self.assertEqual(page.locator('#planform input[type=password]').count(), 0)
                page.locator('#planform input[required][type=checkbox]').check()
                page.get_by_text('Start evaluation →').click()
                page.get_by_text('View report →',exact=True).click(timeout=35000)
            page.locator('[data-action=navigate][data-id=reports]').last.wait_for(state='attached')
            self.assertEqual(page.locator('[data-form=engineer-feedback]').count(),0)
            self.assertIn('/api/runs', checked)
            self.assertFalse(leaked)
            self.assertNotIn(key,page.evaluate('JSON.stringify(localStorage)+JSON.stringify(sessionStorage)'))
            self.assertEqual([c.kwargs['api_key'] for c in factory.call_args_list],[key]*6, [(r['result'],r['action_status']) for r in db.report_evidence(db.records('runs')[0]['report_id'])])
            runs = db.records('runs')
            self.assertEqual(len(runs), 2)
            self.assertTrue(all(r['status'] == 'completed' for r in runs))
            run = runs[-1]
            calls = factory.return_value.__enter__.return_value.models.generate_content.call_args_list
            for call in calls:
                self.assertNotIn('PRIVATE_INSPECTION_MARKER', str(call.kwargs['contents']))
                self.assertNotIn('persona-selection-', str(call.kwargs['contents']))
                self.assertNotIn('persona_reasons', str(call.kwargs['contents']))
                self.assertNotIn('page-signals-1', str(call.kwargs['contents']))
                self.assertNotIn('PRIVATE_DEVELOPER_CHECK', str(call.kwargs['contents']))
                self.assertNotIn('review_criteria', str(call.kwargs['contents']))
                self.assertNotIn('required_objectives', str(call.kwargs['contents']))
            self.assertEqual([call.kwargs['model'] for call in calls], ['gemini-fixture-model'] * 7)
            for saved in runs:
                rows = db.report_evidence(saved['report_id'])
                clicks = [r for r in rows if r['action'] == 'click' and r['result'] == 'executed']
                self.assertEqual(len(clicks), 1)
            self.assertEqual(run['status'],'completed')
            report=db.read(root/'results'/run['report_id']/'report.json')
            self.assertEqual(report['task_outcome'],'unknown')
            self.assertEqual((report['provider'],report['model']), ('gemini','gemini-fixture-model'))
            row=db.report_evidence(run['report_id'])[0]
            self.assertEqual(row['result'],'executed')
            self.assertEqual(set(row['screenshots']),{'after'})
            self.assertEqual(row['capture_policy'],'after_only')
            self.assertNotIn('Before screenshot unavailable.',row['evidence_gaps'])
            self.assertIn('Details open',str(row['after']))
            for p in root.rglob('*.json'):
                self.assertNotIn(key,p.read_text(encoding='utf8'))

    def test_stop_before_navigation_and_security_guards(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(db,'ROOT',Path(folder)):
            from Backend.app.live import run_live
            shutil.copytree(db.DEFAULT_ROOT/'personas',db.ROOT/'personas')
            from Backend.tests.test_accounts import engineer_session
            engineer_session(self)
            c=TestClient(app)
            h={'X-OMNI-Client':'workspace'}
            body=dict(method='live',url='https://staging.example/',instructions='Inspect help',persona_id='first_time_user')
            with patch.dict(os.environ,{'OMNI_PILOT_ORIGIN':'https://elsewhere.example'}):
                self.assertEqual(c.post('/api/plans',json=body,headers=h).status_code,403)
            self.assertEqual(c.post('/api/plans',json=body,headers=dict(h,origin='https://elsewhere.example')).status_code,403)
            plan=c.post('/api/plans',json=body,headers=h).json()
            with patch.dict(os.environ,{'OMNI_MODEL_PROVIDER':'invalid'}):
                self.assertEqual(c.post('/api/runs',json={'plan_id':plan['id']},headers=h).status_code,400)
            db.write(db.safe_file('runs','sample'),dict(id='sample',status='queued',plan=plan,logs=[]))
            self.assertEqual(c.post('/api/runs/sample/stop',headers=h).status_code,200)
            with patch('Backend.app.live.sync_playwright') as launch:
                run_live('sample',plan,lambda *a,**kw:None)
                launch.assert_not_called()
            r=db.read(db.ROOT/'results/exploration_sample/report.json')
            self.assertEqual((r['execution_status'],r['actions_recorded']),('cancelled',0))

    def test_feedback_dispositions_and_key_rejection(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(db,'ROOT',Path(folder)):
            shutil.copytree(db.DEFAULT_ROOT/'personas',db.ROOT/'personas')
            shutil.copytree(db.DEFAULT_ROOT/'results',db.ROOT/'results',ignore=shutil.ignore_patterns('exploration_*'))
            from Backend.tests.test_accounts import engineer_session
            engineer_session(self)
            c=TestClient(app)
            headers={'X-OMNI-Client':'workspace'}
            report=next(r for r in c.get('/api/reports').json() if r['findings'])
            url='/api/reports/'+report['id']
            for assessment in ('accepted','rejected','incorrect','duplicate'):
                r=c.post(url+'/feedback',headers=headers,json={'disposition':assessment,'finding_index':0})
                self.assertEqual(r.status_code,201)
            self.assertEqual(c.post(url+'/feedback',headers=headers,json={'disposition':'accepted'}).status_code,422)
            self.assertEqual(c.post(url+'/feedback',headers=headers,json={'disposition':'comment','comment':'reviewed'}).status_code,201)
            self.assertEqual(len(c.get(url).json()['engineer_feedback']),5)
            plan=c.post('/api/plans',headers=headers,json=dict(method='live',url='https://staging.example/',
                        instructions='Inspect help',persona_id='first_time_user')).json()
            bad='   '
            r=c.post('/api/runs',headers={**headers,'x-omni-gemini-key':bad},json={'plan_id':plan['id']})
            self.assertEqual(r.status_code,400)
            self.assertIn("Configure your Gemini API key",r.text)

            with patch.dict(os.environ, OMNI_MANAGED_AI='1', OMNI_FREE_TIER_CONFIRMED='0'):
                self.assertTrue(c.get('/api/health').json()['managed_ai'])
                self.assertEqual(c.post('/api/gemini/verify',headers=headers,json={}).status_code,403)
                payload={'plan_id':plan['id']}
                self.assertEqual(c.post('/api/runs',headers=headers,json=payload).status_code,503)
                for override in [{'provider':'openai'}, {'model':'gemini-override'}]:
                    self.assertEqual(c.post('/api/runs',headers=headers,json=payload | override).status_code,400)
                self.assertEqual(c.post('/api/runs',headers=headers | {'x-omni-gemini-key':'test'},json=payload).status_code,400)
