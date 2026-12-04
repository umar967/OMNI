"""Local Chrome playback and dashboard-recovery regressions. No external media or model."""
from contextlib import ExitStack
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from playwright.sync_api import sync_playwright
from Backend.app import live, storage
from Backend.task_outcomes import TaskContract, verify


class VideoTests(unittest.TestCase):
    def test_dashboard_search_and_play(self):
        with ExitStack() as stack:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            workspace = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            (root/'index.html').write_text('<h1>Video library</h1><form action="/results.html"><input type="search" aria-label="Search" name="q"></form>')
            (root/'results.html').write_text('<a href="/">Other result</a> <a href="/watch.html">Garden tour</a>')
            (root/'watch.html').write_text("""<h1>Garden tour</h1><video muted autoplay></video><script>
                const c=document.createElement('canvas'), ctx=c.getContext('2d');
                const v=document.querySelector('video'); v.srcObject=c.captureStream(15);
                setInterval(()=>{ctx.fillStyle='green';ctx.fillRect(0,0,20,20)},65);
                </script>""")
            target = ThreadingHTTPServer(('127.0.0.1',0), partial(SimpleHTTPRequestHandler,directory=root))
            threading.Thread(target=target.serve_forever,daemon=True).start()
            stack.callback(target.server_close)
            stack.callback(target.shutdown)
            base = f'http://127.0.0.1:{target.server_port}/'
            stack.enter_context(patch.object(storage,'ROOT',workspace))
            stack.enter_context(patch.dict(os.environ, OMNI_PERSONA_POLICY='neutral_passthrough', OMNI_FINAL_INSPECTION_SECONDS='0'))
            def choose(persona, view, history):
                action, label, value = [('fill','Search','Garden tour'), ('fill','Search','Garden tour'),
                    ('press','Search','Enter'), ('click','Garden tour','')][len(history)]
                control = next(c for c in view['controls'] if c['name']==label)
                if action=='press':
                    self.assertTrue(control['filled'])
                    self.assertEqual(history[-1]['action_status'],'blocked')
                return dict(action=action,target=control['id'],value=value,reason='',area='')
            stack.enter_context(patch.object(live,'explore_next',choose))
            stack.enter_context(patch.object(live,'review_run',return_value={'findings':[], 'persona_feedback':{}}))
            endpoint=dict(strategy='video_playback',expected_url=base+'watch.html',expected_title='Garden tour',title_selector='h1')
            live.run_live('media',dict(persona={'name':'Visitor'}, instructions='Play Garden tour',cases=[],
                url=base,project_id=None,persona_id='visitor',max_actions=25,
                task_contract=dict(description='Play Garden tour',endpoint=endpoint)),Mock())
            folder=workspace/'results/exploration_media'
            history=storage.read(folder/'history.json')
            self.assertEqual([r['action_status'] for r in history],['executed','blocked','executed','executed'])
            self.assertEqual(history[1]['dispatch_state'],'not_dispatched')
            report=storage.read(folder/'report.json')
            self.assertEqual(report['interaction_budget']['outcome'], 'Task Completed')
            self.assertEqual(report['interaction_budget']['dispatched_interactions'], 3)
            self.assertEqual(report['interaction_budget']['extension_count'], 0)
            self.assertEqual(report['task_outcome'],'verified_complete',report['outcome_verification'])
            sample=report['outcome_verification']['evidence'][0]['observed']
            self.assertGreater(sample['end'],sample['start'])
            self.assertTrue(any(f['kind']=='endpoint_match' for f in storage.reports()[0]['verified_observations']))

    def test_boundaries_and_paused_player(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome')
            page=browser.new_page()
            page.route('https://fixture.test/**',lambda route:route.fulfill(content_type='text/html',body='<h1>Clip</h1><video></video>'))
            page.goto('https://fixture.test/')
            contract=TaskContract(description='Play Clip',endpoint=dict(strategy='video_playback',
                expected_url=page.url,title_selector='h1',expected_title='Clip',consent_selector='#consent',
                signin_selector='#signin',unavailable_selector='#unavailable'))
            for state in ('paused','consent','signin','unavailable'):
                page.evaluate("id=>{let n=document.querySelector('h1'); n.id=id;}",state)
                result=verify(page,contract,final=True)
                from Backend.interaction_budget import InteractionBudget
                budget = InteractionBudget(contract.description, 6, [])
                boundary = budget.boundary(result)
                if state in ('consent', 'signin'):
                    self.assertTrue(boundary)
                    self.assertEqual(budget.snapshot([], 'partial')['outcome'], 'Blocked — User Action Required')
                self.assertEqual(result.evidence[0]['observed']['status'],state)
                self.assertNotEqual(result.task_outcome,'verified_complete')
            browser.close()
