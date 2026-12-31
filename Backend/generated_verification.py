"""Developer-only contracts derived from library choices. No prompts or provider calls."""
from decimal import Decimal
from pathlib import Path
import re

from Backend.action_safety import same_origin
from Backend.task_library import BRIEF, GENERAL_BRIEF, generate, VERSION as LIBRARY
from Backend.task_outcomes import VIDEO_SAMPLE, VideoEndpoint

VERSION = 'generated-observation-1'
CHECKS = {
    'shopping.discover': 'Open a relevant product and match its listed price.',
    'shopping.details': 'Open a relevant product with explicit included-item details.',
    'shopping.compare': 'Open the cheaper of two relevant same-currency items.',
    'travel.discover': 'Open a fare for the requested destination and match its price.',
    'travel.compare': 'Open the cheaper of two fares listed together for the same route and day.',
    'shopping.filter': 'Confirm an applied upper price limit and the exact surviving visible offers.',
    'general.browse': 'Follow a topic link to a matching help article with concrete guidance.',
    'shopping.cart': 'Observe the selected product added once to a previously empty visible cart.',
    'entertainment.play': 'Confirm matching title and advancing playback after selection.',
    'entertainment.find-play': 'Confirm matching title and advancing playback after selection.',
}
SAMPLE = Path(__file__).with_name('contract_sample.js').read_text(encoding='utf8')
MONEY = re.compile(r'(?<![\w.])(USD|EUR|GBP|PKR|[$£€])\s*(\d{1,8}(?:\.\d{1,2})?)(?![\w.,])', re.I)


def custom_price(task):
    """Bind only a whole, literal price inquiry. Never strip modifiers to get a match."""
    match = re.fullmatch(r'(?:check|find|look up) the price of ([\w][\w -]{1,79})[.?]?',task,re.I)
    if not match or re.search(r'\b(and|then|or|under|below|over|above|except|without|not|before|after|with|for|from|between|cheapest)\b',match[1],re.I):
        return None
    return dict(version=VERSION, mode='automatic', objective=task, template='custom.price',
                topic=match[1].strip(),condition='Open the exact named item and match its displayed price.')


def build(selection, task, explicit=False):
    if not selection:
        return None if explicit else custom_price(task)
    brief = selection['objective']
    result = generate(brief)
    choice = next((c for c in result['suggestions'] if c['id'] == selection['id']), None)
    if not choice or task != choice['instructions']:
        return None
    match = BRIEF.fullmatch(brief) or GENERAL_BRIEF.fullmatch(brief)
    topic = match[2] or ''
    code = choice['id']
    mode = 'explicit' if explicit else 'automatic' if code in CHECKS else 'manual'
    if not explicit and not topic and code in ('general.browse','entertainment.play','entertainment.find-play',
                                               'shopping.cart','travel.compare'):
        mode = 'manual'
    return dict(version=VERSION, mode=mode, objective=brief, template=code, topic=topic,
                condition=('Use the configured independent endpoint.' if explicit else CHECKS[code]
                           if mode=='automatic' else 'No supported observable test. Developer review required.'))


def sample(page, spec, view, target=None):
    if not spec or spec['mode'] != 'automatic' or not view:
        return None
    try:
        video = spec['template'].startswith('entertainment.')
        result = page.evaluate(SAMPLE, dict(target=target, flight=spec['template'].startswith('travel.'),
                                            cart=spec['template']=='shopping.cart',video=video,
                                            allowed=view.get('visible_text','')))
        if video and target is None and result['heading']:
            endpoint = VideoEndpoint(strategy='video_playback', expected_url=result['url'],
                                     expected_title=result['heading'],title_selector='h1')
            result['playback'] = page.evaluate(VIDEO_SAMPLE,endpoint.model_dump())
        return result
    except Exception:
        # A closed page or detached handle cannot establish either success or failure.
        return None


def money(text):
    found = MONEY.findall(text)
    if len(found) == 1:
        return found[0][0].upper(), Decimal(found[0][1])


def words(text):
    # Only a narrow English synonym set. Avoid arbitrary substring matches.
    aliases = {'backpacks':'backpack','packs':'pack','refunds':'refund'}
    return {aliases.get(w,w) for w in re.findall(r'[\w]+',text.casefold())}


def related(topic, name):
    requested = words(topic)
    return bool(requested) and requested <= words(name)


def relevant_items(topic, heading, items):
    if not topic:
        return True
    if 'backpack' in words(topic) and re.search(r'\b(?:backpacks?|(?:hiking|travel|trail|day|school) ?packs?)\b',heading,re.I):
        return all(related(topic,o['name']) or ('pack' in words(o['name']) and
                   words(topic) - {'backpack'} <= words(o['name'])) for o in items)
    return all(related(topic,o['name']) for o in items)


def context(row, origin):
    if (row.get('action_status') != 'executed' or row.get('result') != 'executed'
            or row.get('dispatch_state') != 'acknowledged' or row['decision']['action'] != 'click'
            or set(row.get('evidence_errors') or {}) - {'before_screenshot', 'after_screenshot'}):
        return None
    # Legacy contracts required paired images. New runs verify the observed transition
    # from both browser samples below, independently of PNG storage.
    if row.get('capture_policy') != 'after_only' and not all(
            row.get('screenshots', {}).get(k) for k in ('before','after')):
        return None
    target = row['decision']['target']
    if type(target) is not int or target not in row['permitted_target_ids']:
        return None
    control, = [c for c in row['before']['controls'] if c['id'] == target]
    if control['name'] != row['target_label']:
        return None
    for phase in ('before','after'):
        view, snapshot = row['model_'+phase], row['contract_'+phase]
        if (not snapshot or snapshot.get('busy') or not same_origin(snapshot['url'],origin)
                or snapshot['url'] != row[phase]['url'] or snapshot['url'] != view['url']):
            return None
        lines = {line.strip() for line in view['visible_text'].splitlines()}
        if not snapshot['heading'] and phase=='before' and any(o['selected'] and o['name'] for o in snapshot['offers']):
            pass  # Product card identity can be visible below the page heading.
        elif snapshot['heading'] not in lines or not snapshot['heading']:
            return None
        if any(line not in lines for line in snapshot['details']):
            return None
        if any(o[k] and o[k] not in lines for o in snapshot['offers'] for k in ('name','price')):
            return None
        if any(value not in lines for value in snapshot.get('cart',{}).values()):
            return None
    return control['target_snapshot']['semantic']


def evidence(spec, history, origin):
    """A proof binds the acknowledged action, both observations and the requested topic."""
    topic, code = spec['topic'], spec['template']
    trail = []
    for row in history:
        if row.get('result') != 'executed':
            continue
        control = context(row,origin)
        if not control:
            trail = []
            continue
        before, after = row['contract_before'],row['contract_after']
        step = row['step']
        moved = before['url'] != after['url'] and control.get('href') == after['url']
        if code == 'shopping.cart':
            name = before['heading']
            if (topic and related(topic,name) and name == after['heading']
                    and before['url']==after['url'] and before.get('cart',{}).get('empty')
                    and re.fullmatch(r'add to (?:the )?cart',row['target_label'],re.I)
                    and after.get('cart') == dict(name=name,quantity='1')):
                return [step], f'An empty visible cart changed to one {name} after the acknowledged addition.'
            continue
        if code.startswith('entertainment.'):
            player = after.get('playback',{})
            title = after['heading']
            play = before.get('paused') and before['url']==after['url'] and before['heading']==title and row['target_label'].lower()=='play'
            if ((play or (moved and row['target_label']==title)) and related(topic,title)
                    and player.get('status')=='playing' and player.get('title')==title
                    and player.get('url')==after['url'] and player['end']>player['start']>=0):
                return [step], f"{title} advanced from {player['start']:.2f} to {player['end']:.2f} seconds."
            continue
        if code == 'general.browse':
            if not moved or not words(after['heading']) & words(row['target_label']):
                trail = []
                continue
            if trail and trail[-1][1] != before['url']:
                trail = []
            if related(topic,row['target_label']):
                trail.append((step,after['url']))
            else:
                trail = []
            if trail and related(topic,after['heading']):
                for d in after['details']:
                    if re.search(r'^(?:allow|wait|within) (?:\d+|one|two|three|four|five|six|seven|eight|nine|ten) (?:business )?(?:hours?|days?|weeks?)\b', d, re.I):
                        return [s for s,_ in trail], f"Reached {after['heading']}: {d}"
            continue
        items = before['offers']
        single = code in ('shopping.discover','custom.price','shopping.details')
        if single:
            items = [o for o in items if o['selected']]
        if not items or (not single and not before['complete']) or not all(o['name'] for o in items):
            continue
        travel = code.startswith('travel.')
        if topic and travel and not related(topic,before['heading']):
            continue
        if code=='custom.price' and items[0]['name'].casefold()!=topic.casefold():
            continue
        if not travel and not relevant_items(topic,before['heading'],items):
            continue
        if len({o['name'].casefold() for o in items}) != len(items):
            continue
        if code == 'shopping.filter':
            label = row['target_label']
            bound = money(label)
            if (not bound or not re.search(r'\bunder\b',label,re.I) or not after['complete']
                    or before['heading'] != after['heading'] or len(items)<2):
                continue
            prices = [money(o['price']) for o in items]
            if not all(p and p[0]==bound[0] for p in prices):
                continue
            keep = {(o['name'],o['price']) for o,p in zip(items,prices) if p[1]<bound[1]}
            actual = [(o['name'],o['price']) for o in after['offers']]
            applied = any(re.fullmatch(r'(?:price range )?under .+ applied[.!]?',line,re.I)
                          and not re.search(r'\b(?:not|never|failed)\b',line,re.I) and money(line)==bound
                          and line not in row['model_before']['visible_text'].splitlines()
                          for line in row['model_after']['visible_text'].splitlines())
            if applied and 0 < len(keep) == len(actual) < len(items) and keep == set(actual):
                return [step], f'{label}: {len(items)} offers narrowed to {len(keep)} matching the limit.'
            continue
        selected = [o for o in items if o['selected']]
        opened = (single and not before.get('dialog') and after.get('dialog')
                  and before['url']==after['url'] and row['target_label'] in
                  (after['heading'], 'View '+after['heading'], 'View item', 'View details'))
        if not (moved or opened) or len(selected)!=1 or selected[0]['name'] != after['heading']:
            continue
        item = selected[0]
        if code == 'shopping.details':
            for d in after['details']:
                if re.match(r'(?:includes?|contains?|comes with)\s+\w.{3,}',d,re.I):
                    return [step], f"{item['name']}: {d}"
            continue
        price = money(item['price'])
        if (not price or money(row['model_after']['visible_text']) != price
                or not any(money(d)==price and (MONEY.fullmatch(d) or
                           re.match(r'^(?:(?:price|current price|sale price)\s*:?\s*|[^·]*·(?:[^·]*·)*\s*)'
                                    + MONEY.pattern + r'(?: including taxes[.].*)?$', d,re.I)
                           and not re.search(r'\b(?:shipping|delivery|fee|discount|saving|savings|deposit|installment)\b',d,re.I))
                           for d in after['details'])):
            continue
        if code.endswith('.compare'):
            if len(items)!=2:
                continue
            other = next(o for o in items if not o['selected'])
            second = money(other['price'])
            if not second or second[0]!=price[0] or price[1]>=second[1]:
                continue
            if travel and not any(re.search(r'\bto\b',d,re.I) and related(topic,d) and
                                  re.search(r'\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|\d{4}-\d\d-\d\d)\b',d,re.I)
                                  for d in before['details']):
                continue
            return [step], f"Opened {item['name']} ({item['price']}) below {other['name']} ({other['price']})."
        return [step], f"Opened {item['name']} with the matching price {item['price']}."
    return None


def proof(report, history):
    spec = report.get('generated_verification')
    if not isinstance(spec,dict) or spec.get('mode')!='automatic' or not history:
        return None
    try:
        source = report.get('library_source')
        if source and source['version'] != LIBRARY:
            return None
        selection = dict(id=source['id'], objective=spec['objective']) if source else None
        if (report['task_contract'].get('endpoint') or report['task_contract']['description'] != report['task']
                or spec != build(selection,report['task'])
                or any(r['step']!=i for i,r in enumerate(history,1))):
            return None
        return evidence(spec,history,report['url'])
    except (KeyError,ValueError,TypeError,AttributeError,IndexError):
        return None
