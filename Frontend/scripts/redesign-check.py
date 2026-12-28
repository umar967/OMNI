"""Exercise the existing frontend with a disposable localhost workspace."""
from pathlib import Path
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[2]
preview = Path(sys.argv[1]) if len(sys.argv)>1 else None
with tempfile.TemporaryDirectory() as tmp:
    for folder in ('personas','screenshots','results'):
        shutil.copytree(root/'Backend'/folder,Path(tmp)/folder,ignore=shutil.ignore_patterns('exploration_*'))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    fixture = """
from Backend.tests.test_accounts import test_engine
from Backend.app import auth, storage
from Backend.app.server import app
import uvicorn, sys
db = test_engine(storage.ROOT)
auth.engine = lambda: db
def fake_delivery(address, code):
    (storage.ROOT/'test-inbox').write_text(code)
auth.signup_mail.deliver = fake_delivery
with db.begin() as conn:
    auth.create(conn, "Admin", "synthetic-admin", "admin", None)
    auth.create(conn, "owner@example.invalid", "synthetic-owner", "engineer", "legacy")
uvicorn.run(app, port=int(sys.argv[1]))
"""
    proc = subprocess.Popen([sys.executable,'-c',fixture,str(port)],
        cwd=root,env=dict(os.environ,OMNI_DATA_DIR=tmp),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with urlopen(base+'/api/health',timeout=1): break
            except OSError: time.sleep(.1)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome')
            context=browser.new_context()
            page=context.new_page()
            page.goto(base)
            page.wait_for_url("**/#login")
            assert page.locator("form input").count() == 2
            page.fill("#account-email","Admin")
            page.fill("#account-password","synthetic-admin")
            page.click("[data-form=account] button.primary")
            page.wait_for_url("**/#admin")
            page.locator("h1",has_text="Admin dashboard").wait_for()
            page.click("[data-action=logout]")
            page.wait_for_url("**/#login")
            def sign_in():
                page.fill("#account-email","owner@example.invalid")
                page.fill("#account-password","synthetic-owner")
                page.click("[data-form=account] button.primary")
                page.wait_for_url("**/#dashboard")
            sign_in()
            page.close()
            page=context.new_page()
            if '--timings' not in sys.argv:
                page.goto(base+'/#builder/new')
                back = page.get_by_role('button', name='Back', exact=True)
                forward = page.get_by_role('button', name='Forward', exact=True)
                page.locator('#pname').wait_for()
                assert back.is_disabled() and forward.is_disabled()
                page.locator('.crumb a[href="#personas"]').click()
                page.locator('.personaCard').first.wait_for()
                back.click()
                page.locator('#pname').wait_for()
                assert back.is_disabled() and forward.is_enabled()
                page.locator('body').press('Alt+ArrowRight')
                page.locator('.personaCard').first.wait_for()
                assert forward.is_disabled()
                page.go_back()
                page.locator('#pname').wait_for()
                page.locator('.crumb a[href="#dashboard"]').click()
                page.locator('.perspective-hero').wait_for()
                assert forward.is_disabled()
            if '--timings' in sys.argv:
                page.add_init_script("""window.readyAt = selector => new Promise(resolve => {
                    const check = () => {
                        if (!document.querySelector(selector)) return;
                        observer.disconnect();
                        resolve(performance.now());
                    };
                    const observer = new MutationObserver(check);
                    observer.observe(document, {childList:true, subtree:true});
                    check();
                }); window.initial = window.readyAt('.perspective-hero');""")
                requests = []
                page.on('request', lambda req: requests.append(req.url) if '/api/' in req.url else None)
                page.goto(base)
                print('initial', round(page.evaluate('window.initial')), 'ms', len(requests), 'requests')
                for cycle in range(3):
                    for route, selector in [('deck','#target'),('personas','.personaCard'),('reports','#reportsearch'),
                                            ('settings','#displayname'),('dashboard','.perspective-hero')]:
                        requests.clear()
                        elapsed = page.evaluate("""async ([route, selector]) => {
                            const start = performance.now();
                            document.querySelector('.sidebar [data-id="'+route+'"]').click();
                            return await window.readyAt(selector) - start;
                        }""", [route, selector])
                        print(cycle, route, round(elapsed), 'ms', len(requests), 'requests')
                sys.exit(0)
            for width in (1440,1024,768,390):
                page.set_viewport_size(dict(width=width,height=900))
                for route,selector in [('login','#account-password'),('signup','#account-confirm'),('dashboard','.perspective-hero'),('deck','#target'),
                        ('personas','.personaCard'),('builder/new','#pname'),('settings','#ai-model'),
                        ('report/first_time_user_report','[data-form=engineer-feedback]')]:
                    if route == 'login':
                        page.context.request.post(base+'/api/auth/logout',headers={'X-OMNI-Client':'workspace'})
                        page.reload()
                        page.wait_for_url('**/#login')
                    if route == 'dashboard':
                        page.goto(base+'/#login')
                        sign_in()
                    page.goto(base+'/#'+route)
                    page.locator(selector).first.wait_for()
                    overflow=page.evaluate('document.documentElement.scrollWidth-innerWidth')
                    assert overflow<=1,(width,route,overflow)
                    if preview and width==1440 and route in ('settings','signup','login','personas'):
                        preview.mkdir(parents=True,exist_ok=True)
                        page.screenshot(path=str(preview/(route+'.png')))
            page.set_viewport_size(dict(width=1440,height=900))
            page.goto(base+'/#personas')
            card = page.locator('.personaCard').first
            assert card.locator('p').first.inner_text().strip()
            card.locator('[data-action=use-persona]').click()
            assert page.locator('#persona').input_value()
            page.reload()
            assert page.locator('#persona').input_value()==''
            rail = page.locator('.rail-toggle')
            expanded = rail.get_attribute('aria-expanded')
            rail.focus()
            rail.press('Enter')
            assert rail.get_attribute('aria-expanded') != expanded
            rail.click()
            page.locator('#instructions').fill('Temporary task')
            page.goto(base+'/#dashboard')
            page.locator('.perspective-hero').wait_for()
            page.goto(base+'/#deck')
            assert page.locator('#instructions').input_value()==''
            assert 'Evaluation Mode' not in page.locator('main').inner_text()
            page.locator('#target').fill('https://example.invalid/')
            page.reload()
            assert page.locator('#target').input_value()==''
            assert page.locator('#persona').input_value()==''
            assert page.locator('#persona option:disabled').count()==0
            assert page.locator('#max-actions').input_value() == '25'
            page.locator('[data-action=logout]').first.click()
            page.wait_for_url('**/#login')
            page.goto(base+'/#signup')
            page.locator('#account-name').fill('River')
            page.locator('#account-email').fill('engineer@example.invalid')
            page.locator('#account-email').press('Tab')
            assert page.locator('#account-password').evaluate("el => el === document.activeElement")
            page.keyboard.type('12345678')
            page.locator('#account-confirm').fill('different')
            assert not page.locator('#account-confirm').evaluate('el=>el.checkValidity()')
            page.locator('#account-confirm').fill('12345678')
            page.locator('[aria-controls=account-password]').click()
            assert page.locator('#account-password').get_attribute('type')=='text'
            page.locator('[data-form=account] button.primary').click()
            page.locator('#signup-code').wait_for()
            page.locator('#signup-code').fill((Path(tmp)/'test-inbox').read_text())
            page.locator('[data-form=account] button.primary').click()
            page.wait_for_url('**/#dashboard')
            page.get_by_role('heading',name='Welcome back, River.',exact=True).wait_for()
            assert 'engineer@example.invalid' not in page.locator('body').inner_text()
            page.locator('[data-action=logout]').first.click()
            page.wait_for_url('**/#login')
            sign_in()
            page.goto(base+'/#settings')
            page.locator('#ai-model').fill('gemini-2.5-flash')
            page.context.grant_permissions(['clipboard-read','clipboard-write'], origin=base)
            unexpected = []
            def guard_credentials(route):
                req = route.request
                if req.method != 'POST' or not req.url.endswith('/api/runs'):
                    if 'x-omni-gemini-key' in req.headers or req.url.endswith('/api/gemini/verify'):
                        unexpected.append(req.method)
                        return route.abort()
                return route.fallback()
            page.context.route('**/api/**', guard_credentials)
            for raw, message in [('', 'Enter your Gemini API key'), (' \t ', 'Enter your Gemini API key')]:
                page.locator('#provider-key').fill(raw)
                page.get_by_role('button',name='Save configuration').click()
                page.locator('#toast').filter(has_text=message).wait_for()
                assert page.locator('#remove-key').is_disabled()
            page.locator('#provider-key').fill('')
            page.evaluate("navigator.clipboard.writeText('synthetic-preview')")
            page.locator('#provider-key').press('Control+v')
            assert page.locator('#provider-key').input_value()=='synthetic-preview'
            assert page.locator('#provider-key').get_attribute('type')=='password'
            assert page.locator('[data-form=provider] input, [data-form=provider] select').count()==2
            assert 'synthetic-preview' not in page.evaluate('JSON.stringify(localStorage)+JSON.stringify(sessionStorage)')
            page.get_by_role('button',name='Save configuration').click()
            page.locator('#remove-key:enabled').wait_for()
            assert page.locator('#provider-key').input_value()==''
            page.goto(base+'/#personas')
            names = page.locator('.personaCard h2')
            names.first.wait_for()
            assert set(names.all_inner_texts()) >= set('Oliver James David Margaret Anna Daniel Sophia Emma Noah'.split())
            for route, fields in [('builder/new',['#pname','#pgoal','#pcriteria']),
                                  ('project-new',['#projname','#projurl','#projdesc']),
                                  ('reports',['#reportsearch']),('settings',['#displayname']),
                                  ('report/first_time_user_report',['textarea[name=comment]']),
                                  ('deck',['#target','#instructions'])]:
                page.goto(base+'/#'+route)
                for selector in fields:
                    field = page.locator(selector)
                    field.fill('')
                    field.press_sequentially('Fixture')
                    assert field.input_value() == 'Fixture', (route,selector)
            page.locator('#target').fill('https://example.invalid/')
            page.locator('#method').select_option('screenshot')
            page.locator('#screenshot').select_option(index=1)
            page.locator('#persona').select_option('first_time_user')
            page.get_by_text('Prepare review plan').click()
            page.locator('#planform').wait_for()
            plan_url = page.url
            assert page.locator('#planform input[type=password]').count()==0
            page.get_by_text('Add case').click()

            def failed_request(tab, expected_key, expected_model):
                with tab.expect_request(lambda req: req.url.endswith('/api/runs')) as outbound:
                    tab.get_by_text('Start evaluation').click()
                assert outbound.value.headers.get('x-omni-gemini-key') == expected_key
                assert outbound.value.post_data_json['model'] == expected_model
                tab.locator('.busy').wait_for(state='detached')

            page.context.route('**/api/runs', lambda route: route.fulfill(
                status=400, json={'detail':'Mocked provider unavailable'}))
            failed_request(page, 'synthetic-preview', 'gemini-2.5-flash')
            failed_request(page, 'synthetic-preview', 'gemini-2.5-flash')
            other = page.context.new_page()
            other.goto(plan_url)
            other.get_by_text('Configure Gemini in Settings').click()
            other.locator('#ai-model').fill('gemini-fixture-two')
            other.locator('#provider-key').fill('synthetic-two')
            other.get_by_text('Save and return to plan').click()
            failed_request(other, 'synthetic-two', 'gemini-fixture-two')
            failed_request(page, 'synthetic-preview', 'gemini-2.5-flash')
            other.goto(base+'/#settings')
            other.locator('#provider-key').fill('synthetic-replacement')
            other.get_by_text('Save configuration').click()
            other.locator('.busy').wait_for(state='detached')
            other.goto(plan_url)
            failed_request(other, 'synthetic-replacement', 'gemini-fixture-two')
            other.goto(base+'/#settings')
            other.get_by_text('Remove session key').click()
            other.goto(plan_url)
            other.get_by_text('Configure Gemini in Settings').wait_for()
            other.close()

            legacy = page.context.new_page()
            legacy.route('**/api/health', lambda route: route.fulfill(json={'provider':'ollama','model':'qwen3:4b'}))
            dispatched = []
            legacy.on('request', lambda req: dispatched.append(True) if req.url.endswith('/api/runs') else None)
            legacy.goto(plan_url)
            legacy.get_by_text('Configure Gemini in Settings').click()
            legacy.locator('#ai-model').fill('gemini-fixture')
            legacy.locator('#provider-key').fill('synthetic-legacy')
            legacy.get_by_text('Save and return to plan').click()
            legacy.get_by_text('Start evaluation').click()
            legacy.locator('#toast').filter(has_text='Restart OMNI').wait_for()
            assert not dispatched
            legacy.close()

            page.goto(base+'/#settings')
            page.clock.install()
            page.locator('#provider-key').fill('synthetic-expiring')
            page.get_by_text('Save configuration').click()
            page.locator('.busy').wait_for(state='detached')
            page.goto(plan_url)
            page.get_by_text('Start evaluation').wait_for()
            page.clock.fast_forward(30*60*1000+1)
            page.get_by_text('Configure Gemini in Settings').click()
            page.locator('#provider-key').fill('synthetic-reload')
            page.get_by_text('Save and return to plan').click()
            page.get_by_text('Start evaluation').wait_for()
            page.reload()
            page.get_by_text('Configure Gemini in Settings').wait_for()
            assert 'synthetic-' not in page.evaluate('JSON.stringify(localStorage)+JSON.stringify(sessionStorage)')
            assert not unexpected, 'Credential configuration unexpectedly contacted the API'
            browser.close()
            print('Passed four viewport widths, eight routes, deck reset and credential controls.')
    finally:
        proc.terminate()
        proc.wait()
