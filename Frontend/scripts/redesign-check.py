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
    proc = subprocess.Popen([sys.executable,'-m','uvicorn','Backend.app.server:app','--port',str(port)],
        cwd=root,env=dict(os.environ,OMNI_DATA_DIR=tmp),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with urlopen(base+'/api/health',timeout=1): break
            except OSError: time.sleep(.1)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome')
            page=browser.new_page()
            for width in (1440,1024,768,390):
                page.set_viewport_size(dict(width=width,height=900))
                for route,selector in [('login','.authinner'),('dashboard','.perspective-hero'),('deck','#target'),
                        ('personas','.personaCard'),('builder/new','#pname'),('settings','#preview-key'),
                        ('report/first_time_user_report','[data-form=engineer-feedback]')]:
                    page.goto(base+'/#'+route)
                    page.locator(selector).first.wait_for()
                    overflow=page.evaluate('document.documentElement.scrollWidth-innerWidth')
                    assert overflow<=1,(width,route,overflow)
                    if preview and width==1440 and route in ('settings','deck','dashboard'):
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
            rail.click()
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
            assert page.locator('#persona option:disabled,#max-actions').count()==0
            page.goto(base+'/#settings')
            page.locator('#preview-provider').select_option('Gemini')
            page.locator('#preview-key').fill('synthetic-preview')
            page.locator('[data-action=preview-key]').click()
            assert page.locator('#preview-key').get_attribute('type')=='text'
            assert 'synthetic-preview' not in page.evaluate('JSON.stringify(localStorage)+JSON.stringify(sessionStorage)')
            page.locator('[data-action=clear-preview]').click()
            assert page.locator('#preview-key').input_value()==''
            browser.close()
            print('Passed four viewport widths, seven routes, deck reset and credential controls.')
    finally:
        proc.terminate()
        proc.wait()
