"""Run from the repo root in a dedicated process. Local Chrome + scripted Gemini transport."""
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

from playwright.sync_api import sync_playwright
import uvicorn

from Backend.app import auth, storage as db
from Backend.app.server import app
from Backend.research.m9_sites import Site

ROOT = Path(__file__).resolve().parent
CUSTOM = {'browser': 'browse_first', 'filter_user':'neutral', 'searcher':'search_first'}
CASES = [
    ('inline','power_user','/inline','Add Summit Pack to the cart',None,
     ['Add to cart'],'Cart updated','I would find the cart update useful alongside the product.'),
    ('visitor','first_time_user','/shop','Test shopping for backpacks','shopping.discover',
     ['View details'],'Includes a rain cover','I would like seeing what comes with the pack before deciding.'),
    ('advanced','power_user','/flights','Test travel for Oslo','travel.compare',
     ['View economy fare'],'USD 92 including taxes','I would prefer the tax information alongside both fares.'),
    ('labels','low_tech_user','/shop','Test shopping for backpacks','shopping.details',
     ['View details'],'Includes a rain cover','I would find the list of included accessories helpful.'),
    ('range','filter_user','/shop','Test shopping for backpacks','shopping.filter',
     ['Price range under $50'],'Under $50 applied','I would like a simple way to clear the price range.'),
    ('support','browser','/help','Test help center for refunds','general.browse',
     ['Returns and refunds','Refund timing'],'five business days','I would prefer seeing refund timing on the first help page.'),
    ('chosen','searcher','/shop','Test shopping cart for backpacks','shopping.cart',
     ['View details','Add to cart'],'Cart updated','I would like seeing the quantity next to the item.'),
    ('correct','first_time_user','/products/summit','Add Summit Pack to the cart',None,
     ['Add to cart'],'Cart updated','I would find an itemized cart helpful.'),
    ('wrong','searcher','/broken','Add Summit Pack to the cart',None,
     ['Add to cart'],'Ridge Pack','I expected the same pack name in my cart.'),
]


def field(prompt, label):
    return json.loads(next(line[len(label):] for line in prompt.splitlines() if line.startswith(label)))


class Script:
    """Only act on a unique permitted control. Never supply completion assertions."""
    def __init__(self, labels, comment, anchor):
        self.labels = list(labels)
        self.anchor = anchor
        self.comment = comment
        self.calls = 0
        self.errors = []

    def __call__(self, **kwargs):
        self.calls += 1
        prompt = kwargs['contents']
        from Backend.generated_verification import CHECKS
        if any(text in prompt for text in (*CHECKS.values(),'contract_before','contract_after',
                                          'generated_verification','generated-observation-1')):
            self.errors.append('verification contract leaked')
        for marker in ('persona_reasons','persona-selection-', 'page-signals-', 'M9_PRIVATE',
                       'review_criteria','required_objectives', 'm9-dummy-key'):
            if marker in prompt:
                self.errors.append('internal context leaked: '+marker)
        return self.respond(prompt)

    def respond(self, prompt):
        if 'CURRENT VIEWPORT: ' in prompt:
            controls = field(prompt,'CURRENT VIEWPORT: ')['controls']
            reply = dict(action='stop',target=-1,value='',reason='End of fixture visit',area='Visit')
            if self.labels:
                label = self.labels.pop(0)
                matches = [c for c in controls if c.get('name') == label]
                if len(matches) == 1:
                    reply.update(action='click',target=matches[0]['id'],reason=label)
                else:
                    self.errors.append('Unavailable or ambiguous control: '+label)
        else:
            entries = field(prompt, 'Feedback excerpt catalog: ')
            controls = [e for e in entries if e['phase']=='after' and self.anchor in e['excerpt']]
            item = dict(comment=self.comment)
            if controls:
                e = controls[-1]
                item.update(steps=[e['step']],evidence=e['excerpt'],evidence_id=e['id'])
            reply = dict(persona_feedback=dict(overall_impression=item))
        return SimpleNamespace(text=json.dumps(reply))


def setup(stack, workspace):
    shutil.copytree(db.DEFAULT_ROOT/'personas',workspace/'personas')
    stack.enter_context(patch.object(db,'ROOT',workspace))
    for name,strategy in CUSTOM.items():
        nav = dict(strategy=strategy, filtering='prefer' if name=='filter_user' else 'neutral')
        db.save_persona(name,dict(schema_version='1.0',profile=dict(name=name.title(), navigation=nav),
                                  provenance=dict(origin='custom')))
    site = ThreadingHTTPServer(('127.0.0.1',0),Site)
    stack.callback(site.server_close)
    threading.Thread(target=site.serve_forever,daemon=True).start()
    stack.callback(site.shutdown)
    origin = f'http://127.0.0.1:{site.server_port}'
    stack.enter_context(patch.dict(os.environ,OMNI_PILOT_ORIGIN=origin,OMNI_PERSONA_POLICY='provisional_pilot_v1',
                                  GEMINI_API_KEY=''))
    client = stack.enter_context(patch('Backend.agents.gemini_requests.genai.Client'))
    stack.enter_context(patch.object(auth,'identify',return_value=dict(
        role='engineer',username='fixture',display_name='Fixture',workspace='legacy')))
    sock = stack.enter_context(socket.socket())
    sock.bind(('127.0.0.1',0))
    base = f'http://127.0.0.1:{sock.getsockname()[1]}/'
    server = uvicorn.Server(uvicorn.Config(app,log_level='error'))
    thread = threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
    thread.start()
    stack.callback(thread.join,8)
    stack.callback(setattr,server,'should_exit',True)
    for _ in range(150):
        if server.started:
            break
        time.sleep(.05)
    browser = stack.enter_context(sync_playwright()).chromium.launch(channel='chrome',headless=True)
    stack.callback(browser.close)
    page = browser.new_page(viewport=dict(width=1440,height=960))
    page.set_default_timeout(15000)
    page.goto(base+'#settings')
    page.locator('#ai-model').fill('gemini-fixture-model')
    page.locator('#provider-key').fill('m9-dummy-key')
    page.get_by_text('Save configuration').click()
    page.locator('#remove-key:enabled').wait_for()
    page.on('dialog', lambda dialog: dialog.accept() if dialog.message.startswith('Inspect ' + origin + '?') else dialog.dismiss())
    return page,base,origin,client.return_value.__enter__.return_value.models.generate_content


def visit(ctx, case, output, actor=None):
    page,base,origin,transport = ctx
    code,persona,path,brief,expected,labels,marker,comment = case
    script = actor if actor is not None else Script(labels,comment,marker)
    transport.side_effect = script
    page.goto(base+'#deck')
    page.locator('#target').fill(origin+path)
    page.locator('#persona').select_option(persona)
    page.locator('#instructions').fill(brief)
    signals = {}
    if expected:
        with page.expect_response('**/api/tasks/inspect') as response:
            page.get_by_text('Prepare review plan →').click()
        signals = response.value.json()['inspection']['signals']
        page.get_by_text('Optional related tasks').click()
        first = page.locator('#task-suggestions [data-action="use-suggestion"]').first
        actual = first.get_attribute('data-id')
        if actual != expected:
            raise AssertionError((code,actual,expected,signals))
        first.click()
        page.locator("#instructions").wait_for()
    if code in ('chosen','correct','wrong','inline'):
        endpoint = dict(strategy='cart_product',expected_url=origin+dict(wrong='/wrong-cart',inline='/inline').get(code,'/cart'),
                        container_selector='#cart',ready_selector='[role=status]',item_selector='.item',
                        name_selector='h2',quantity_selector='output',product_name='Summit Pack',empty_selector='.empty',
                        complete_collection=True,only_requested_product=True)
        page.locator('details:has(#endpoint) summary').click()
        page.locator('#endpoint').fill(json.dumps(endpoint))
    page.get_by_text('Prepare review plan →').click()
    page.locator('#planform').wait_for()
    page.locator('#planform textarea').first.fill('M9_PRIVATE')
    page.locator('#planform input[required][type=checkbox]').check()
    if script.calls:
        raise AssertionError('Planning invoked provider')
    previous = {r['id'] for r in db.records('runs')}
    page.get_by_text('Start evaluation →').click()
    try:
        page.get_by_text('View report →',exact=True).click(timeout=50000)
    except Exception:
        print(page.locator('main').inner_text()[-700:],script.errors,flush=True)
        raise
    page.locator('[data-form=engineer-feedback]').wait_for()
    run, = [r for r in db.records('runs') if r['id'] not in previous]
    folder = db.directory('results')/run['report_id']
    report = db.read(folder/'report.json')
    history = db.read(folder/'history.json')
    actions = [r for r in history if r['result']=='executed']
    item = (report.get('persona_feedback') or {}).get('overall_impression') or {}
    verdict = report['objective_report']['executive_status']
    rendered = page.locator('main').inner_text()
    shots = [folder/'evidence'/r['screenshots'][phase] for r in actions for phase in ('before','after')]
    if not all(f.read_bytes().startswith(b'\x89PNG\r\n\x1a\n') for f in shots):
        script.errors.append('missing screenshot data')
    if actor is None and ([r['target_label'] for r in actions] != labels or script.labels):
        script.errors.append('action trace mismatch')
    if report['interaction_budget']['dispatched_interactions'] != len(labels if actor is None else actions):
        script.errors.append('dispatch count mismatch')
    if report['persona_id'] != persona or report.get('library_source',{}).get('id') != expected:
        script.errors.append('plan source mismatch')
    if actor is not None:
        comment = actor.comment
    if not item.get('evidence_id') or (actor is None and marker not in item.get('evidence','')) or item.get('classification') != 'ux_hypothesis':
        script.errors.append('feedback anchor or classification mismatch')
    if any('m9-dummy-key' in f.read_text(encoding='utf8') for f in folder.glob('*.json')):
        raise AssertionError('key in report')
    page.screenshot(path=output/(code+'.png'),full_page=True)
    shutil.copytree(folder,output/code,ignore=shutil.ignore_patterns('browser_state.json'))
    return dict(case=code,persona=persona,signals=signals,task=report['task'],
                selected=report.get('library_source',{}).get('id'),calls=script.calls,
                execution=report['execution_status'],review=report['review_status'],
                endpoint=report['task_outcome'],verdict=verdict,
                clicks=len(actions),feedback=item.get('comment'),evidence=item.get('evidence_id'),
                rendered=comment in rendered and verdict in rendered,
                screenshots=len(shots),quote=item.get('evidence'),
                reached=bool(actions and marker in actions[-1]['after']['visible_text']),
                errors=script.errors)


def main():
    with ExitStack() as stack:
        workspace = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        out = ROOT/'generated'/'m9'
        out.mkdir(parents=True,exist_ok=True)
        output = Path(tempfile.mkdtemp(dir=out))
        print(output,flush=True)
        ctx = setup(stack,workspace)
        results = []
        for case in CASES:
            result = visit(ctx,case,output)
            results.append(result)
            print(result,flush=True)
            (output/'summary.json').write_text(json.dumps(results,indent=2),encoding='utf8')
        baseline = json.loads((ROOT/'benchmark_m9.json').read_text(encoding='utf8'))
        for row, previous in zip(results,baseline,strict=True):
            for field in ('case','persona','selected','task','clicks','feedback','screenshots','signals'):
                if row[field] != previous[field]:
                    raise AssertionError((field,row['case']))
            outcome = dict(inline='verified_complete',correct='verified_complete',chosen='verified_complete',
                           wrong='verified_incomplete').get(row['case'],'unknown')
            verdict = dict(inline='TASK COMPLETED',wrong='TASK NOT COMPLETED').get(row['case'],'COMPLETION UNVERIFIED')
            if row['case'] in ('visitor','advanced','labels','range','support','correct','chosen'):
                outcome, verdict = 'verified_complete', 'TASK COMPLETED'
            if (row['errors'] or not row['reached'] or not row['rendered'] or row['endpoint'] != outcome
                    or row['verdict'] != verdict or row['review'] != 'completed' or row['execution'] != 'finished'):
                raise AssertionError(row)


if __name__ == '__main__':
    main()
