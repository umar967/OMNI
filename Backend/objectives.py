"""Conservative instruction decomposition and read-only interpretation of browser evidence."""
import re
from urllib.parse import urlsplit
from Backend.action_safety import same_origin
from Backend.objective_interpreter import interpret

from Backend.cart_observations import cart_result, capture_final_cart
from Backend.task_outcomes import TaskContract, evaluate_sample


def record_navigation(page, url, report):
    """Capture the main document outcome without persisting browser error text."""
    try:
        response = page.goto(url, wait_until='domcontentloaded')
    except Exception:
        report['initial_navigation'] = {'status': 'navigation_error'}
        raise
    if response is not None and type(response.status) is int:
        report['initial_navigation'] = {'status': 'response', 'http_status': response.status}


def legacy_stages(instruction):
    """Frozen Milestone 1 baseline, also used when projecting historical reports."""
    yield 'open', 'Open the starting website', None
    for clause in re.split(r'\s+(?:and then|then|and)\s+(?=(?:search|find|add|open|play|watch|inspect|verify|select)\b)|[.;]\s+(?=[A-Z])', instruction, flags=re.I):
        clause = clause.strip(' .')
        search = re.fullmatch(r'(?:search for|find) (.+)', clause, re.I)
        cart = re.fullmatch(r'add (.+?) (?:to|in|into) (?:the |my )?cart', clause, re.I)
        video = re.fullmatch(r'(?:play|watch) (.+)', clause, re.I)
        if re.fullmatch(r'open the (?:starting )?(?:website|site)', clause, re.I):
            continue
        if search:
            yield 'search', clause, search[1]
        elif cart:
            items = re.split(r'\s+and\s+(?=\d+\s)', cart[1], flags=re.I)
            quantities = [re.fullmatch(r'([1-9][0-9]{0,3})\s+(.+)', item) for item in items]
            if all(quantities):
                for match in quantities:
                    yield 'addition', f'Add {match[1]} {match[2]}', (match[2], int(match[1]))
                    yield 'quantity', f"Confirm {match[1]} × {match[2]} in the cart", (match[2], int(match[1]))
                continue
            if re.search(r'\b(most expensive|highest.priced|cheapest|lowest.priced)\b', cart[1], re.I):
                yield 'inspect', 'Inspect the available relevant products', None
                yield 'compare', 'Identify ' + cart[1], None
                yield 'product', 'Open the selected product', None
            yield 'add', clause, cart[1]
            yield 'cart', 'Verify the requested product and quantity in the cart', cart[1]
        elif video:
            yield 'video', clause, video[1]
        elif clause.lower().startswith('open '):
            yield 'detail', clause, clause[5:].strip()
        else:
            yield 'other', clause or 'Original task unavailable', None


def stages(instruction, *, parser=interpret):
    """Project intent into evidence stages. New families stay manual by default."""
    yield 'open', 'Open the starting website', None
    for goal in parser(instruction or 'Original task unavailable')['goals']:
        kind, clause, subject = goal['intent'], goal['text'], goal['subject']
        if kind == 'start':
            continue
        if kind == 'add_to_cart' and not goal['review']:
            items = goal['constraints']['items']
            if 'ranking' in goal['constraints']:
                yield 'inspect', 'Inspect the available relevant products', None
                yield 'compare', 'Identify ' + subject, None
                yield 'product', 'Open the selected product', None
            if all(i['quantity'] is not None for i in items):
                for item in items:
                    name, qty = item['product'], item['quantity']
                    yield 'addition', f'Add {qty} {name}', (name, qty)
                    yield 'quantity', f'Confirm {qty} × {name} in the cart', (name, qty)
            else:
                yield 'add', clause, subject
                yield 'cart', 'Verify the requested product and quantity in the cart', subject
        else:
            if goal['review'] and kind in ('video', 'detail', 'search'):
                kind = 'review_' + kind
            yield kind, clause, subject


def cart_count(record, contract_data, name):
    if record.get('verifier') != 'dom-endpoint-v1':
        return None
    for evidence in record.get('evidence', []):
        if evidence.get('conditions') != contract_data.get('endpoint'):
            continue
        try:
            contract = TaskContract.model_validate(contract_data)
            check = evaluate_sample(contract, evidence['observed'], final=True)
            if check.task_outcome in ('verified_complete','verified_incomplete'):
                return sum(int(r['quantity']) for r in evidence['observed']['rows']
                           if ' '.join(r['name'].split()) == ' '.join(name.split()))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return None


def cart_transition(history, contract_data, proofs):
    """A visible add workflow, never a claim about an unobserved count delta."""
    endpoint = contract_data.get('endpoint') or {}
    if (endpoint.get('strategy') != 'cart_product' or endpoint.get('expected_quantity') != 1
            or len(proofs) != 1 or proofs[0][0] != 'verified_complete' or not proofs[0][1].get('final')):
        return
    name = endpoint['product_name']
    clicks = [r for r in history if re.fullmatch('add to (?:the )?cart', r.get('target_label') or '', re.I)
              and r.get('dispatch_state') != 'not_dispatched']
    if len(clicks) != 1:
        return
    row = clicks[0]
    step = row.get('step')
    if (not isinstance(step,int) or step < 1 or step > len(history) or history[step-1] is not row
            or proofs[0][1].get('step') not in range(step,len(history)+1)
            or row.get('action_status') != 'executed' or row.get('dispatch_state') != 'acknowledged'
            or row.get('decision',{}).get('action') != 'click' or row.get('cart_before')
            or any(r.get('decision',{}).get('action') != 'stop' for r in history[step:])):
        return
    before, after = row.get('before') or {}, row.get('after') or {}
    url = endpoint['expected_url']
    if (not before.get('url') or before['url'] == url or after.get('url') != url
            or name not in before.get('visible_text','').splitlines()
            or name not in after.get('visible_text','').splitlines()
            or re.search('cart updated|added to (the )?cart',before.get('visible_text',''),re.I)
            or any((r.get('before') or {}).get('url') == url for r in history[:step])
            or len([c for c in before.get('controls',[]) if c.get('name') == row['target_label']]) != 1):
        return
    record = row.get('cart_after') or {}
    samples = record.get('evidence') or []
    if (len(samples) != 1 or samples[0].get('step') != step
            or (samples[0].get('observed') or {}).get('cart_update') is not True):
        return
    if record.get('task_outcome') != 'verified_complete' or cart_count(record,contract_data,name) != 1:
        return
    if evaluate_sample(TaskContract.model_validate(contract_data),samples[0]['observed']).task_outcome == 'verified_complete':
        return step


def objective_report(report, history, *, legacy=False):
    from Backend.generated_verification import proof
    automatic = None if legacy else proof(report,history)
    contract_data = report.get('task_contract') or {}
    instruction = report.get('task') or contract_data.get('description') or ''
    endpoint = contract_data.get('endpoint') or {}
    verification = report.get('outcome_verification') or {}
    proofs = []
    records = [verification]
    if endpoint.get('strategy') in ('product_search','product_detail'):
        records = [row.get('endpoint_inspection') or {} for row in history] + records
    for record in records:
        for evidence in record.get('evidence', []):
            if record.get('verifier') != 'dom-endpoint-v1' or evidence.get('conditions') != endpoint:
                continue
            try:
                contract = TaskContract.model_validate(contract_data)
                verified = evaluate_sample(contract, evidence['observed'], final=evidence.get('final', False))
                if verified.task_outcome == record.get('task_outcome'):
                    proofs.append((verified.task_outcome, evidence))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    objectives = []
    parser = legacy_stages if legacy else stages
    goals = list(parser(instruction))
    transition = None if legacy else cart_transition(history, contract_data, proofs)
    product = endpoint.get('product_name')
    spec = report.get('generated_verification') or {}
    choice = (spec.get('template') == 'shopping.cart' and spec.get('mode') == 'explicit'
              and [g[0] for g in goals] == ['open','select','add_to_cart']
              and goals[1][2] == 'one of the ' + str(spec.get('topic')) and goals[2][2] == 'it'
              and isinstance(product,str) and endpoint.get('strategy') == 'cart_product' and endpoint.get('expected_quantity') == 1)
    if choice:
        goals[-1] = ('add', goals[-1][1], product)
        goals.append(('cart','Verify the requested product and quantity in the cart',product))
    for number, (kind, expected, subject) in enumerate(goals, 1):
        status, actual, certainty, refs = 'Unable to verify', 'No independent evidence establishes this objective.', 'Unknown', []
        if kind == 'open' and history:
            before = history[0].get('before') or {}
            start, landed = report.get('url') or '', before.get('url') or ''
            nav = report.get('initial_navigation') or {}
            root_landing = (nav.get('status') == 'response' and 200 <= (nav.get('http_status') or 0) < 300
                            and same_origin(landed,start) and urlsplit(start).path in ('','/')
                            and not urlsplit(start).query and not urlsplit(start).fragment)
            if landed and (landed == start or root_landing) and (before.get('controls') or before.get('visible_text')):
                actual = ('The starting URL and page content were observed.' if landed == start else
                          f"The starting website returned HTTP {nav['http_status']}. The first observation contained page content on the same origin at {urlsplit(landed).path}.")
                status, certainty = 'Completed', 'Confirmed'
                refs = [history[0].get('step')]
        matches = []
        for row in history:
            action = (row.get('decision') or {}).get('action')
            label = str(row.get('target_label') or '').lower()
            if ((kind == 'search' and action in ('fill','press','click') and 'search' in label)
                or (kind in ('add','cart','addition') and action == 'click' and re.search(r'add to (cart|bag|basket)', label))
                or (kind == 'video' and action == 'click' and (label == 'play' or label == subject.lower()))):
                matches.append(row)
        if matches:
            row = matches[-1]
            refs = [r['step'] for r in matches]
            actual = f"Recorded {row['decision']['action']} on {row['target_label']}. Endpoint confirmation is unavailable."
            if row.get('action_status') == 'executed':
                actual = f"The browser executed {row['decision']['action']} on {row['target_label']}. The requested result was not independently confirmed."
            elif row.get('action_status') == 'outcome_unknown':
                actual = 'Dispatch began, but the journal has no acknowledgement. The resulting state is unknown.'
            if (kind != 'cart' and row.get('action_status') == 'blocked'
                    and row.get('dispatch_state') == 'not_dispatched'
                    and not any(r.get('action_status') == 'executed' for r in matches)):
                status, actual, certainty = 'Blocked', f"The latest matching action was withheld: {row.get('result')}.", 'Confirmed'
            elif row.get('action_status') == 'blocked':
                actual = 'The latest related action was blocked. The objective itself has no independent confirmation.'
        elif kind in ('add','search','video') and history:
            actions = [r.get('decision', {}).get('action') for r in history]
            complete_trace = all(r.get('journal_version') == 1 and r.get('step') == i
                                 for i, r in enumerate(history, 1))
            possible = {'add': {'click','press'}, 'search': {'fill','press','click'},
                        'video': {'click','press','home','back'}}[kind]
            if complete_trace and actions[-1] == 'stop' and not possible.intersection(actions):
                status, actual, certainty = 'Not attempted', 'The journal ends with stop before a matching interaction was attempted.', 'Confirmed'
                refs = [history[-1]['step']]
        strategy = endpoint.get('strategy')
        binding = {'video':('video_playback','expected_title'), 'search':('product_search','query_value'),
                   'detail':('product_detail','product_name'), 'cart':('cart_product','product_name')}.get(kind)
        if binding and strategy == binding[0] and subject.casefold() == str(endpoint.get(binding[1])).casefold():
            for outcome, evidence in proofs:
                refs = [evidence['step']] if evidence.get('step') else []
                sample = evidence['observed']
                if outcome == 'verified_complete':
                    status, actual, certainty = 'Completed', 'The independent browser inspection matched the requested endpoint.', 'Confirmed'
                    if kind == 'video':
                        actual = f"The requested title matched and the player clock advanced from {sample['start']:.2f} to {sample['end']:.2f} seconds."
                    elif kind == 'search':
                        actual = 'The verifier observed the requested query and a matching product in the ready results.'
                    elif kind == 'cart':
                        actual = 'The complete cart inspection matched the requested product and quantity.'
                    elif kind == 'detail':
                        actual = 'The ready product detail page matched the configured URL and exact product name.'
                elif outcome == 'verified_incomplete':
                    status, actual, certainty = 'Not completed', 'The final inspection contradicted the expected endpoint.', 'Confirmed'
                if sample.get('status') in ('signin','consent') or (
                        outcome == 'verified_incomplete' and sample.get('status') in ('unavailable','media_error')):
                    status = 'Blocked' if sample['status'] in ('signin','consent') else 'Not completed'
                    actual, certainty = 'Player inspection recorded ' + sample['status'] + '.', 'Confirmed'
        if kind == 'compare':
            actual = 'No verified comparison covers prices for the full set of relevant products.'
        if kind == 'inspect':
            actual = 'The evidence does not establish which relevant products the persona inspected.'
        if kind == 'product':
            actual = 'No independently matched product detail page establishes which version was opened.'
        if kind == 'open' and status == 'Unable to verify':
            actual = 'A content observation at the requested starting URL is missing. The cause is unknown.'
        if kind == 'open':
            navigation = report.get('initial_navigation') or {}
            if navigation.get('status') == 'navigation_error':
                status, actual, certainty = 'Unable to verify', 'Initial navigation raised a browser error before a document response was confirmed.', 'Confirmed'
            elif navigation.get('http_status', 0) >= 400:
                status, actual, certainty = 'Not completed', f"The starting document returned HTTP {navigation['http_status']}.", 'Confirmed'
        source = 'journal' if refs else 'insufficient evidence'
        if kind == 'video' and status == 'Unable to verify' and matches and re.search(r'\bepisode\b', instruction, re.I):
            actual += ' The evidence does not establish the requested episode identity and advancing playback together.'
        if kind != 'open' and status == 'Unable to verify' and history and history[-1].get('action_status') == 'outcome_unknown':
            last = history[-1]
            failure = 'timed out' if str(last.get('automation_error')).startswith('TimeoutError:') else 'did not return successfully'
            actual = (f"Step {last.get('step')} ({last.get('target_label') or 'browser action'}) {failure} after dispatch began. "
                      "The action may have taken effect. No automatic retry was made.")
            if not last.get('after'):
                actual += ' No after-observation was available.'
            refs, source = [last.get('step')], 'journal'
        if kind == 'cart' and binding and strategy == binding[0] and proofs and certainty == 'Confirmed':
            source = 'independent endpoint'
        if choice and kind == 'select' and transition and transition > 1:
            nav = history[transition-2]
            start, end = nav.get('before') or {}, nav.get('after') or {}
            if (nav.get('action_status') == 'executed' and nav.get('dispatch_state') == 'acknowledged'
                    and nav.get('decision',{}).get('action') == 'click'
                    and start.get('url') != end.get('url') == history[transition-1]['before']['url']
                    and all(product in view.get('visible_text','').splitlines() for view in (start,end))):
                status, certainty, source = 'Completed','Confirmed','independent endpoint'
                refs = [nav['step'],transition]
                actual = f'Navigation from the listing led to {product}, the developer-specified cart target. Category membership relies on that configuration.'
        if kind == 'add' and transition and subject.casefold() == product.casefold():
            status, certainty, source = 'Completed','Confirmed','independent endpoint'
            refs = [transition]
            actual = f'After the acknowledged add, the cart reported an update and showed one {product}. Final inspection confirmed it. The prior quantity was not observable.'
        if kind == 'addition' and not matches:
            actual = 'No before-and-after cart evidence establishes the requested addition.'
        if (kind == 'addition' and strategy == 'cart_items') or (kind == 'add' and strategy == 'cart_product'):
            name, qty = subject if kind == 'addition' else (subject, 1)
            requested = endpoint.get('requested_items', {}) if kind == 'addition' else {endpoint.get('product_name'):1}
            total, changed = 0, []
            for row in matches:
                if row.get('action_status') != 'executed' or row.get('dispatch_state') != 'acknowledged':
                    continue
                before = cart_count(row.get('cart_before', {}), contract_data, name)
                after = cart_count(row.get('cart_after', {}), contract_data, name)
                if before is not None and after is not None and after > before:
                    total += after - before
                    changed.append(row['step'])
            if total == qty and requested.get(name) == qty:
                status, actual = 'Completed', f"Complete cart samples recorded an increase of {qty} for {name} across acknowledged add actions."
                certainty, refs, source = 'Confirmed', changed, 'independent endpoint'
        if kind == 'quantity' and strategy == 'cart_items':
            name, qty = subject
            if endpoint.get('requested_items', {}).get(name) == qty:
                for outcome, evidence in proofs:
                    if outcome not in ('verified_complete', 'verified_incomplete'):
                        continue
                    counts = sum(int(row['quantity']) for row in evidence['observed']['rows']
                                 if ' '.join(row['name'].split()) == ' '.join(name.split()))
                    status = 'Completed' if counts == qty else 'Not completed'
                    actual = f"The inspected cart contained {counts} × {name}; expected {qty}."
                    refs = [evidence['step']] if evidence.get('step') else []
                    source, certainty = 'independent endpoint', 'Confirmed'
                    if counts == qty and outcome == 'verified_incomplete' and endpoint.get('only_requested_product', True):
                        extra = any(row['name'] not in endpoint['requested_items'] for row in evidence['observed']['rows'])
                        if extra:
                            status, actual = 'Not completed', actual + ' The cart also contained an unrequested item.'
        elif binding and proofs and status in ('Completed','Not completed'):
            source = 'independent endpoint'
        if not endpoint and kind in ('addition','quantity','add','cart'):
            recognized = cart_result(report, history, kind, subject, matches)
            if recognized:
                status, actual, refs = recognized
                source, certainty = 'observed cart', 'Confirmed'
        if automatic and kind != 'open':
            refs, actual = automatic
            status, certainty, source = 'Completed', 'Confirmed', 'generated observation'
        evidence_rows = []
        for row in history:
            if row.get('step') in refs:
                decision = row.get('decision') or {}
                evidence_rows.append(dict(step=row['step'], action=decision.get('action'), target=decision.get('target'),
                    execution=row.get('action_status'), dispatch=row.get('dispatch_state'),
                    timestamp=row.get('timestamps', {}).get('decision_saved'), url=row.get('before', {}).get('url'),
                    after_available=bool(row.get('after')), changed_fields=[k for k,v in row.get('observed_change', {}).items() if v],
                    screenshots=list(row.get('screenshots', {})), capture_errors=list(row.get('evidence_errors', {}))))
        code = {'Completed':'VERIFIED','Not completed':'FAILED','Blocked':'BLOCKED','Not attempted':'NOT ATTEMPTED','Unable to verify':'UNVERIFIED'}[status]
        objectives.append(dict(id=f"objective-{number}", expected=expected, status=status, verification_status=code, source=source, evidence=evidence_rows, actual=actual, reason_certainty=certainty, steps=refs))
    complete = all(item['status']=='Completed' for item in objectives)
    executive = 'TASK COMPLETED' if complete else ('TASK NOT COMPLETED' if any(o['status'] in ('Not completed','Not attempted','Blocked') for o in objectives) else 'COMPLETION UNVERIFIED')
    return dict(executive_status=executive, verdict=executive.title(), objectives=objectives,
                explanation='Every required objective was independently verified.' if complete else
                next((o['expected'] + ': ' + o['actual'] for o in objectives if o['verification_status'] in ('FAILED','BLOCKED','NOT ATTEMPTED')),
                     next(o['expected'] + ': ' + o['actual'] for o in objectives if o['verification_status'] != 'VERIFIED')))


def final_inspection(report, contract, page, observe, release):
    if not contract.endpoint and any(kind == 'cart' or kind == 'quantity' for kind, _, _ in stages(contract.description)):
        capture_final_cart(report, page, observe, release)


def assess_report(report, history, *, legacy=False):
    assessment = objective_report(report, history, legacy=legacy)
    report['objective_report'] = assessment
    spec = report.get('generated_verification')
    if isinstance(spec,dict) and spec.get('mode') == 'automatic' and not (report.get('task_contract') or {}).get('endpoint'):
        from Backend.generated_verification import VERSION
        facts = [o for o in assessment['objectives'] if o['source']=='generated observation']
        status = 'verified_complete' if facts and assessment['executive_status']=='TASK COMPLETED' else 'unknown'
        report['task_outcome'] = status
        report['outcome_verification'] = dict(verifier=VERSION,task_outcome=status,
            reason=facts[0]['actual'] if facts else assessment['explanation'],
            evidence=[dict(id=o['id'],steps=o['steps'],observed=o['actual'],condition=spec.get('condition')) for o in facts],
            limitations=['Visible browser evidence only. No conclusion about intent, comprehension or backend state.'])
    if not (report.get('task_contract') or {}).get('endpoint'):
        status = {'TASK COMPLETED':'verified_complete', 'TASK NOT COMPLETED':'verified_incomplete'}.get(assessment['executive_status'], 'unknown')
        if any(o['source'] == 'observed cart' for o in assessment['objectives']):
            report['task_outcome'] = status
            report['outcome_verification'] = dict(verifier='observed-cart-v1', task_outcome=status,
                reason=assessment['explanation'], evidence=[dict(id=o['id'], observed=o['actual'], steps=o['steps'])
                for o in assessment['objectives'] if o['source']=='observed cart'], limitations=['Visible cart observations only.'])
    if history and history[-1].get('decision', {}).get('action') == 'stop':
        report['persona_stop_statement'] = history[-1]['decision'].get('reason', '')
    budget = report.get('interaction_budget')
    if budget:
        budget.update(completed=[o['expected'] for o in assessment['objectives'] if o['status']=='Completed'],
                      remaining=[o['expected'] for o in assessment['objectives'] if o['status']!='Completed'])
        if budget.get('outcome') in ('Task Not Completed','Task Completed'):
            budget['outcome'] = assessment['verdict']
