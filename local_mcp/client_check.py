"""Local integration client. The subprocess replaces GUI inputs only for this test."""
import asyncio
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

TEST_SERVER = """
import sys,server
server.session.http.base_url=sys.argv[1]
server.desktop.login=lambda:dict(username='test@example.invalid',password='fixture-sign-in')
server.desktop.key=lambda:'synthetic-byok'
server.desktop.approve=lambda title,details: 'DENY' not in details
try:
    server.server.run(transport='stdio')
finally:
    server.session.logout()
"""

async def check(base,origin):
    params=StdioServerParameters(command=sys.executable,args=['-c',TEST_SERVER,base])
    async with stdio_client(params) as (reader,writer),ClientSession(reader,writer) as client:
        await exercise(client,origin)
        print('11 stdio tools, denied requests, feedback and safe stop passed.')


async def exercise(client,origin,http=False):
    await client.initialize()
    tools=(await client.list_tools()).tools
    assert len(tools)==(10 if http else 11) and not any('password' in str(t.inputSchema) or 'api_key' in str(t.inputSchema) for t in tools)
    async def call(name,fail=False,**args):
        res=await client.call_tool('omni_'+name,args)
        assert 'synthetic-byok' not in str(res) and 'fixture-sign-in' not in str(res)
        assert bool(res.isError)==fail,(name,str(res.content)[:240])
        return res.structuredContent
    assert (await call('list_personas'))['personas']
    who='first_time_user'
    assert (await call('get_persona',persona_id=who))['id']==who
    await call('get_report',report_id='../other',fail=True)
    brief=dict(objective='Test shopping for backpacks',persona_id=who)
    library=await call('generate_tasks',**brief)
    assert library['suggestions']
    await call('inspect_website',url='https://outside.invalid/',fail=True,**brief)
    url=origin+'/shop'
    suggestions=await call('inspect_website',url=url,**brief)
    choice=suggestions['suggestions'][0]
    plan=await call('create_plan',url=url,instructions=choice['instructions'],suggestion_id=choice['id'],**brief)
    blocked=await call('create_plan',url=url,persona_id=who,instructions='DENY request')
    model='gemini-fixture-model'
    await call('start_evaluation',plan_id=blocked['id'],model=model,fail=True)
    run=await call('start_evaluation',plan_id=plan['id'],model=model)
    for _ in range(120):
        status=await call('get_status',run_id=run['id'])
        if status['status'] in ('completed','failed'): break
        await asyncio.sleep(.5)
    assert status['status']=='completed',status
    rid=status['report_id']
    report=await call('get_report',report_id=rid)
    print('Dashboard result',report['verdict'],flush=True)
    assert report['verdict']=='TASK COMPLETED' and report['simulated_feedback']
    assert (await call('list_reports'))['total']==1
    assert report['dashboard'].endswith('#report/'+rid)
    if not http:
        await call('submit_feedback',report_id=rid,disposition='comment',comment='Review fixture')
    await call('stop_evaluation',run_id=run['id'],fail=True)
    second=await call('start_evaluation',plan_id=plan['id'],model=model)
    assert (await call('stop_evaluation',run_id=second['id']))['stop_requested']
    for _ in range(100):
        final=await call('get_status',run_id=second['id'])
        if final['status'] in ('completed','failed'): break
        await asyncio.sleep(.5)
    assert final['status']=='failed',final
    return rid


if __name__=='__main__':
    asyncio.run(check(*sys.argv[1:]))
