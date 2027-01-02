"""Local SDK + OAuth + dashboard + Chrome integration. No live model or cloud account."""
import asyncio
import base64
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import socket
import sys
import tempfile
import threading
from contextlib import asynccontextmanager
from http.server import ThreadingHTTPServer
from urllib.parse import urlencode, urlsplit, parse_qs
from unittest.mock import patch

import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
HEADERS = {'X-OMNI-Client':'workspace'}
CALLBACK = 'http://127.0.0.1:8766/callback'


async def authorize(page, base, scopes, deny=False):
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    shared = dict(client_id='omni-local',redirect_uri=CALLBACK,resource=base+'/mcp')
    state = secrets.token_urlsafe()
    params = dict(shared,response_type='code',scope=scopes,state=state,
                  code_challenge=challenge,code_challenge_method='S256')
    await page.goto(base+'/authorize?'+urlencode(params))
    assert '#connections/' in page.url, urlsplit(page.url).path
    await page.locator('[data-action=connection-deny]' if deny else '[data-action=connection-approve]').click()
    await page.wait_for_url(CALLBACK+'*')
    query = parse_qs(urlsplit(page.url).query)
    assert query['state']==[state]
    if deny:
        assert query['error']==['access_denied']
        return
    data = dict(shared,grant_type='authorization_code',code=query['code'][0],code_verifier=verifier)
    async with httpx.AsyncClient(base_url=base,trust_env=False) as client:
        assert (await client.post('/token',data=dict(data,resource=base+'/wrong'))).status_code == 400
        assert (await client.post('/token',data=dict(data,code_verifier='a'*64))).status_code == 400
        response = await client.post('/token',data=data)
        assert response.status_code == 200,response.status_code
        assert (await client.post('/token',data=data)).status_code == 400
        return response.json()['access_token']


@asynccontextmanager
async def connect(base, token):
    async with httpx.AsyncClient(headers={'Authorization':'Bearer '+token},trust_env=False) as http:
        async with streamable_http_client(base+'/mcp',http_client=http,terminate_on_close=False) as (r,w,_):
            async with ClientSession(r,w) as client:
                await client.initialize()
                yield client


async def workflow(base,origin,provider):
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(channel='chrome')
        pages=[]
        for name in ('first','second'):
            page=await browser.new_page()
            page.set_default_timeout(6000)
            await page.route(CALLBACK+'*',lambda route:route.fulfill(content_type='text/html',body='Done'))
            result=await page.request.post(base+'/api/auth/login',headers=HEADERS,
                data=dict(username=name+'@example.invalid',password='fixture-password'))
            assert result.status==200
            pages.append(page)
        page,other=pages
        async with httpx.AsyncClient(base_url=base,trust_env=False) as public:
            assert (await public.post('/mcp',json={})).status_code==401
            for path in ['oauth-authorization-server','oauth-protected-resource/mcp']:
                assert (await public.get('/.well-known/'+path)).status_code==200
        await authorize(page,base,'personas',deny=True)
        token=await authorize(page,base,'personas plans runs reports')
        limited=await authorize(other,base,'reports')
        async with connect(base,token) as client, connect(base,limited) as restricted:
            async def call(name,**args):
                result=await client.call_tool('omni_'+name,args)
                assert not result.isError,(name,str(result.content)[:150])
                assert 'synthetic-byok' not in str(result)
                return result.structuredContent
            assert (await restricted.call_tool('omni_list_personas',{})).isError
            assert (await call('list_personas'))['personas']
            who='first_time_user'
            assert (await call('get_persona',persona_id=who))['name']
            assert (await call('generate_tasks',persona_id=who,objective='Test shopping for backpacks'))['suggestions']
            plan=await call('create_plan',persona_id=who,url=origin+'/shop',instructions='Open the product details',max_actions=5)
            args=dict(plan_id=plan['id'],model='gemini-fixture-model')
            denied=await call('start_evaluation',**args)
            await page.goto(denied['approval_url'])
            await page.click('[data-action=connection-deny]')
            await page.wait_for_url(base+'/#connections')
            assert (await call('get_status',request_id=denied['request_id']))['status']=='denied'
            item=await call('start_evaluation',**args)
            key=item['request_id']
            path=base+'/api/connections/'+key
            assert (await other.request.post(path,headers=HEADERS,data={'approve':True})).status==404
            assert not provider.called
            assert (await page.request.post(path,headers=HEADERS,data={'approve':True})).status==400
            assert not provider.called
            await page.goto(base+'/#settings')
            assert await page.locator('#ai-provider').count() == 0
            await page.fill('#ai-model','gpt-fixture')
            await page.fill('#provider-key','synthetic-openai')
            await page.locator('[data-form=provider]').evaluate('(form)=>form.requestSubmit()')
            await page.wait_for_function("document.querySelector('#provider-key').value === ''")
            await page.fill('#ai-model',args['model'])
            await page.locator('[data-form=provider]').evaluate('(form)=>form.requestSubmit()')
            await page.locator('#toast').filter(has_text='Enter your API key').wait_for()
            assert 'synthetic-openai' not in await page.evaluate('JSON.stringify(localStorage)+JSON.stringify(sessionStorage)')
            await page.fill('#provider-key','synthetic-byok')
            await page.locator('[data-form=provider]').evaluate('(form)=>form.requestSubmit()')
            await page.evaluate('(key)=>{location.hash="connections/"+key}',key)
            await page.click('[data-action=connection-approve]')
            await page.wait_for_url(base+'/#execution/*')
            assert (await page.request.post(path,headers=HEADERS,data={'approve':True})).status==404
            for _ in range(100):
                final=await call('get_status',request_id=key)
                if final['status'] in ('completed','failed'):
                    break
                await asyncio.sleep(.4)
            assert final['status']=='completed',final['status']
            rid=final['report_id']
            assert (await call('get_report',report_id=rid))['dashboard']==base+'/#report/'+rid
            assert final['evidence']==base+'/#evidence/'+rid
            await page.goto(final['evidence'])
            await page.wait_for_selector('[data-id="Evidence"].primary')
            links = await call('get_report',report_id=rid)
            assert links['analytics'] == base+'/#analytics/ungrouped'
            guest = await browser.new_page()
            await guest.goto(links['compare'])
            await guest.fill('#account-email','first@example.invalid')
            await guest.fill('#account-password','fixture-password')
            await guest.press('#account-password','Enter')
            await guest.wait_for_selector('#history-first', timeout=12000)
            assert guest.url == links['compare']
            await guest.close()
            await page.goto(links['compare'])
            await page.wait_for_selector('#history-first')
            assert await page.input_value('#history-first') == rid
            assert (await other.request.get(base+'/api/reports/'+rid+'/evidence')).status==404
            assert (await restricted.call_tool('omni_get_report',{'report_id':rid})).isError
            assert (await call('list_reports'))['total']==1
            from client_check import answer_turns
            previous=provider.call_count
            connected=await call('start_evaluation',plan_id=plan['id'])
            await page.goto(connected['approval_url'])
            await page.click('[data-action=connection-approve]')
            await page.wait_for_url(base+'/#execution/*')
            async def watch_call(tool, **kwargs):
                result = await call(tool, **kwargs)
                if tool == 'get_status' and (result.get('turn') or {}).get('number') == 1:
                    assert result['watch_live'] == page.url+'/watch'
                    await page.wait_for_selector('img[src^="data:image/jpeg;base64,"]', timeout=12000)
                return result
            await answer_turns(watch_call,request_id=connected['request_id'])
            assert provider.call_count==previous
            withdrawn=await call('start_evaluation',**args)
            assert (await call('stop_evaluation',request_id=withdrawn['request_id']))['status']=='withdrawn'
            stale=await call('start_evaluation',**args)
            plan_path=base+'/api/plans/'+plan['id']
            saved=await (await page.request.get(plan_path)).json()
            cases=[{k:c[k] for k in ('id','title','expected','selected')} for c in saved['cases']]
            cases[-1]['selected']=False
            edit=await page.request.put(plan_path,headers=HEADERS,data={'cases':cases})
            assert edit.status==200,edit.status
            stale_path=base+'/api/connections/'+stale['request_id']
            refused=await page.request.post(stale_path,headers=HEADERS,data={'approve':True})
            assert refused.status==409,refused.status
        await page.goto(base+'/#connections')
        await page.click('[data-action=disconnect]')
        await page.get_by_text('No connected apps.').wait_for()
        async with httpx.AsyncClient(base_url=base,trust_env=False) as http:
            assert (await http.post('/mcp',headers={'Authorization':'Bearer '+token},json={})).status_code==401
            revoked=await http.post('/revoke',data={'token':limited,'client_id':'omni-local','token_type_hint':'access_token'})
            assert revoked.status_code==200,revoked.status_code
            assert (await http.post('/mcp',headers={'Authorization':'Bearer '+limited},json={})).status_code==401
        await browser.close()
        print('OAuth consent, PKCE, audience, replay, scopes, isolation, run approval, reports and revocation passed.')


async def main():
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
        os.environ.update(OMNI_MCP_LOCAL='1',OMNI_MCP_PORT=str(port),OMNI_STORAGE='json')
        from Backend.app import auth,storage
        from Backend.app.server import app
        from Backend.tests.test_accounts import test_engine
        from Backend.research.benchmark_m9 import Script,Site
        root=Path(tmp)
        shutil.copytree(ROOT/'Backend'/'personas',root/'personas')
        storage.ROOT=root
        engine=test_engine(root)
        auth.engine=lambda:engine
        with engine.begin() as db:
            for name,workspace in [('first','legacy'),('second','second')]:
                auth.create(db,name+'@example.invalid','fixture-password','engineer',workspace)
        site=ThreadingHTTPServer(('127.0.0.1',0),Site)
        os.environ['OMNI_PILOT_ORIGIN']=origin=f'http://127.0.0.1:{site.server_port}'
        threading.Thread(target=site.serve_forever,daemon=True).start()
        runner=uvicorn.Server(uvicorn.Config(app,log_level='error',access_log=False))
        worker=threading.Thread(target=runner.run,kwargs={'sockets':[sock]},daemon=True)
        worker.start()
        try:
            for _ in range(150):
                if runner.started: break
                await asyncio.sleep(.03)
            assert runner.started
            script=Script(['View details'],'I would like seeing the included accessories.','Includes a rain cover')
            with patch('Backend.agents.gemini_requests.genai.Client') as provider:
                provider.return_value.__enter__.return_value.models.generate_content.side_effect=script
                await workflow(f'http://127.0.0.1:{port}',origin,provider)
                assert provider.called and not script.errors
                assert all('synthetic-byok' not in p.read_text(encoding='utf8') for p in root.rglob('*.json'))
        finally:
            runner.should_exit=True
            worker.join(10)
            site.shutdown()
            site.server_close()
            engine.dispose()


if __name__=='__main__':
    asyncio.run(main())
