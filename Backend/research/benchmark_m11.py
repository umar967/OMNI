"""Offline Chrome verifier benchmark. No AI, account, server or external requests."""
from hashlib import sha256
import json
import mimetypes
import sys
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from Backend.action_journal import ActionJournal
from Backend.app.server import resolve_plan
from Backend.app.visual_evidence import capture_step
from Backend.explore_website import observe, execute, release
from Backend.generated_verification import sample
from Backend.objectives import assess_report
from Backend.persona_engine.resolver import resolve_persona
from Backend.persona_engine.session import PerceptionSession
from Backend.task_library import generate

ROOT = Path(__file__).resolve().parent
LAB = ROOT.parents[2]/'OMNI-TestLab'/'dist'
BASE = 'https://fixture.test'
STYLE = """<style>body{font:18px system-ui;margin:5%}article,li,td,th,aside{padding:14px}
button,a{font:inherit;padding:8px}table{background:#eef7ff}</style>"""
GRID = """<main><h1>Boots</h1><article class="product-card"><h2>Orion boots</h2>
<span class="price">$45</span><a href="/item">View item</a></article></main>"""
TABLE = """<main><h1>Boots</h1><table><thead><tr><th>Product</th><th>Price</th><th>Details</th></tr></thead>
<tbody><tr><th scope="row">Orion boots</th><td data-price="45">$45</td>
<td><a href="/item">View item</a></td></tr></tbody></table></main>"""
LIST = """<main><h1>Boots</h1><ul><li itemscope itemtype="https://schema.org/Product">
<span itemprop="name">Orion boots</span> <span itemprop="price">$45</span>
<button onclick="document.querySelector('dialog').showModal()">View item</button></li></ul>
<dialog><h2>Orion boots</h2><p itemprop="price">$45</p></dialog></main>"""
ITEM = '<main><h1>Orion boots</h1><p class="price">$45</p></main>'
BAG = """<main><h1>Orion boots</h1><button onclick="add()">Add to cart</button>
<aside aria-label="Shopping cart"><p>Your cart is empty</p></aside>
<script>function add(){document.querySelector('aside').innerHTML =
'<div class="cart-item"><h2>Orion boots</h2><output>1</output></div>'}</script></main>"""
FILTER = """<main><h1>Boots</h1><button onclick="apply()">Under $50</button>
<div role="status"></div><article class="product"><h2>Orion boots</h2><span class="price">$45</span></article>
<article class="product" id="expensive"><h2>Fog boots</h2><span class="price">$70</span></article>
<script>function apply(){document.querySelector('#expensive').hidden=true;
document.querySelector('[role=status]').innerText='Under $50 applied'}</script></main>"""
# Each case supplies a route fixture and action. Expected outcomes are used only for scoring.
CASES = [
    ('lab-chair',None,None,'Form Lounge Chair','discover','chair',True),
    ('lab-sale',None,None,'Arc Table Lamp','discover','lamp',True),
    ('grid',GRID,ITEM,'View item','discover','boots',True),
    ('table',TABLE,ITEM,'View item','discover','boots',True),
    ('dialog',LIST,None,'View item','discover','boots',True),
    ('custom',TABLE,ITEM,'View item',None,'Check the price of Orion boots',True),
    ('custom-constraint',GRID,ITEM,'View item',None,'Check the price of Orion boots under $30',False),
    ('shipping',GRID,'<main><h1>Orion boots</h1><p>Shipping $45</p></main>','View item','discover','boots',False),
    ('busy',GRID,ITEM.replace('<main>', '<main aria-busy="true">'),'View item','discover','boots',False),
    ('different-item',GRID,ITEM.replace('Orion','Comet'),'View item','discover','boots',False),
    ('wrong-price',GRID,ITEM.replace('$45','$54'),'View item','discover','boots',False),
    ('missing',GRID,'<main><h1>Orion boots</h1><p>Success!</p></main>','View item','discover','boots',False),
    ('dialog-mismatch',LIST.replace('<h2>Orion','<h2>Comet'),None,'View item','discover','boots',False),
    ('filter',FILTER,None,'Under $50','filter','boots',True),
    ('stale-filter',FILTER.replace('hidden=true','hidden=false'),None,'Under $50','filter','boots',False),
    ('contradiction',FILTER.replace('Under $50 applied','Under $50 applied. Error: not updated'),None,'Under $50','filter','boots',False),
    ('drawer',BAG,None,'Add to cart','cart','boots',True),
    ('basket',BAG.replace('Shopping cart','Shopping bag').replace('cart is empty','bag is empty')
        .replace('cart-item','basket-item').replace('output','span class="quantity"',1).replace('</output>','</span>'),
        None,'Add to cart','cart','boots',True),
    ('duplicate',BAG.replace('>1<','>2<'),None,'Add to cart','cart','boots',False),
    ('false-toast',BAG.replace('cart-item','notice').replace('<output>1</output>','Added successfully'),None,'Add to cart','cart','boots',False),
    ('wrong-cart',BAG.replace('<h2>Orion','<h2>Comet'),None,'Add to cart','cart','boots',False),
]


# Additional layouts authored after the original paired comparison. Do not tune on these.
RECORDS = """<main><h1>Second-hand records</h1>
<section data-product-id="r17"><h3>Blue Vinyl</h3><div data-price="18">GBP 18</div>
<a href="/item">Inspect pressing</a></section></main>"""
RECORD = '<main><h1>Blue Vinyl</h1><p>Price: GBP 18</p><p>Includes a printed sleeve.</p></main>'
STUDIO = """<main><h1>Clay Mug</h1><button onclick="show()">Add to cart</button>
<div data-cart>Shopping basket is empty</div>
<script>function show(){document.querySelector('[data-cart]').innerHTML =
'<section data-cart-item><h3>Clay Mug</h3><span data-quantity>1</span></section>'}</script></main>"""
ADDITIONAL = [
    ('records',RECORDS,RECORD,'Inspect pressing','discover','vinyl',True),
    ('sleeve',RECORDS,RECORD,'Inspect pressing','details','vinyl',True),
    ('literal',RECORDS,RECORD,'Inspect pressing',None,'Look up the price of Blue Vinyl',True),
    ('structured-only',RECORDS,'<main><h1>Blue Vinyl</h1><div data-price="18">GBP 18</div></main>',
     'Inspect pressing','discover','vinyl',True),
    ('different-currency',RECORDS,RECORD.replace('GBP','USD'),'Inspect pressing','discover','vinyl',False),
    ('subtotal',RECORDS,RECORD.replace('Price:', 'Basket subtotal:'),'Inspect pressing','discover','vinyl',False),
    ('different-pressing',RECORDS,RECORD.replace('Blue Vinyl','Blue Vinyl Deluxe'),
     'Inspect pressing',None,'Find the price of Blue Vinyl',False),
    ('studio',STUDIO,None,'Add to cart','cart','mug',True),
    ('studio-duplicate',STUDIO.replace('>1<','>3<'),None,'Add to cart','cart','mug',False),
    ('studio-busy',STUDIO.replace('<div data-cart>', '<div data-cart aria-busy="true">'),
     None,'Add to cart','cart','mug',False),
]


def visit(page, case, folder):
    code, start, destination, label, kind, topic, expected = case
    def serve(route):
        url = urlsplit(route.request.url)
        if url.netloc != 'fixture.test' or url.scheme != 'https' or route.request.method != 'GET':
            return route.abort()
        if start is None:
            path = (LAB/(url.path.removeprefix('/OMNI-TestLab/').lstrip('/') or 'index.html')).resolve()
            if LAB.resolve() in path.parents and path.is_file():
                return route.fulfill(path=path,content_type='application/javascript' if path.suffix=='.js'
                                     else mimetypes.guess_type(path)[0] or 'application/octet-stream')
            return route.abort()
        body = destination if url.path=='/item' else start
        return route.fulfill(content_type='text/html',body=STYLE+body) if body else route.abort()
    page.route('**/*',serve)
    url = BASE+('/OMNI-TestLab/#/products' if start is None else '/catalog')
    person = {'name':'Fixture visitor'}
    plan = dict(persona=person,method='live',url=url,instructions=topic,preconditions=[])
    if kind:
        brief = 'Test shopping for '+topic
        choice = next(c for c in generate(brief)['suggestions'] if c['id']=='shopping.'+kind)
        plan.update(instructions=choice['instructions'],library_selection=dict(id=choice['id'],objective=brief))
    resolve_plan(plan)
    spec = plan.get('generated_verification')
    page.goto(url)
    page.wait_for_timeout(700 if start is None else 100)
    if start is None:
        page.locator('.product-name').filter(has_text=label).evaluate("e=>e.closest('article').scrollIntoView({block:'center'})")
        page.wait_for_timeout(600)
    perception = PerceptionSession(resolve_persona(person),'provisional_pilot_v1')
    history = []
    journal = ActionJournal(folder/'history.json',history)
    before, handles = observe(page)
    try:
        view = perception.perceive(before)
        while (not any(c['name']==label for c in view.model_observation['controls'])
               and perception.policy.scan(view)):
            view = perception.perceive(before)
        names = {c['id']:c['name'] for c in view.model_observation['controls']}
        candidates = [i for i,n in names.items() if n==label]
        if len(candidates)!=1:
            raise AssertionError((code,label,names))
        target = candidates[0]
        row = journal.begin(1,before,dict(action='click',target=target,value='',reason='Fixture selection'),0)
        perception.record_before(journal,row,view)
        journal.capture(row,page,folder,'before',capture_step,handles[target])
        journal.update(row,contract_before=sample(page,spec,row['model_before'],handles[target]))
        result = perception.execute(journal,row,view,execute,page,handles,url)
        if result!='executed':
            raise AssertionError((code,result))
    finally:
        release(handles)
    journal.observe_after(row,page,observe,release,settle_ms=450)
    perception.record_after(journal,row)
    journal.capture(row,page,folder,'after',capture_step)
    journal.update(row,contract_after=sample(page,spec,row['model_after']))
    report = dict(task=plan['instructions'],url=url,task_contract=plan['task_definition']['contract'],
                  generated_verification=spec,library_source=plan.get('library_source'))
    assess_report(report,history)
    (folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    verdict = report['objective_report']['executive_status']
    return dict(case=code,expected=expected,verdict=verdict,match=(verdict=='TASK COMPLETED')==expected)


def main():
    additional = '--additional' in sys.argv
    out = ROOT/'generated'/'m11'
    out.mkdir(exist_ok=True,parents=True)
    run = Path(tempfile.mkdtemp(dir=out))
    print(run,flush=True)
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome',headless=True)
        for case in ADDITIONAL if additional else CASES:
            page = browser.new_page(viewport=dict(width=1366,height=768),service_workers='block')
            page.set_default_timeout(6000)
            try:
                results.append(visit(page,case,run/case[0]))
                print(results[-1],flush=True)
            finally:
                page.context.close()
        browser.close()
    summary = dict(lab=None if additional else sha256((LAB/'index.html').read_bytes()).hexdigest(),
                   results=results)
    (run/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    if any(not r['match'] and not r['expected'] for r in results):
        raise AssertionError('Unsupported completion detected. See summary.json.')


if __name__=='__main__':
    main()
