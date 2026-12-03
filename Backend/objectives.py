"""Conservative instruction decomposition and read-only interpretation of browser evidence."""
import re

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


def stages(instruction):
    yield 'open', 'Open the starting website', None
    for clause in re.split(r'\s+(?:and then|then|and)\s+(?=(?:search|find|add|open|play|watch|inspect|verify|select)\b)|[.;]\s+(?=[A-Z])', instruction, flags=re.I):
        clause = clause.strip(' .')
        search = re.fullmatch(r'(?:search for|find) (.+)', clause, re.I)
        cart = re.fullmatch(r'add (.+?) to (?:the |my )?cart', clause, re.I)
        video = re.fullmatch(r'(?:play|watch) (.+)', clause, re.I)
        if re.fullmatch(r'open the (?:starting )?(?:website|site)', clause, re.I):
            continue
        if search:
            yield 'search', clause, search[1]
        elif cart:
            if re.search(r'\b(most expensive|highest.priced|cheapest|lowest.priced)\b', cart[1], re.I):
                yield 'inspect', 'Inspect the available relevant products', None
                yield 'compare', 'Identify ' + cart[1], None
                yield 'product', 'Open the selected product', None
            yield 'add', clause, cart[1]
            yield 'cart', 'Verify the requested product and quantity in the cart', cart[1]
        elif video:
            yield 'video', clause, video[1]
        else:
            yield 'other', clause or 'Original task unavailable', None


def objective_report(report, history):
    contract_data = report.get('task_contract') or {}
    instruction = report.get('task') or contract_data.get('description') or ''
    endpoint = contract_data.get('endpoint') or {}
    verification = report.get('outcome_verification') or {}
    proofs = []
    for evidence in verification.get('evidence', []):
        if verification.get('verifier') != 'dom-endpoint-v1' or evidence.get('conditions') != endpoint:
            continue
        try:
            contract = TaskContract.model_validate(contract_data)
            verified = evaluate_sample(contract, evidence['observed'], final=evidence.get('final', False))
            if verified.task_outcome == verification.get('task_outcome'):
                proofs.append((verified.task_outcome, evidence))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue

    objectives = []
    for kind, expected, subject in stages(instruction):
        status, actual, certainty, refs = 'Unable to verify', 'No independent evidence establishes this objective.', 'Unknown', []
        if kind == 'open' and history:
            before = history[0].get('before') or {}
            if before.get('url') and before['url'] == report.get('url') and (before.get('controls') or before.get('visible_text')):
                status, actual, certainty = 'Completed', 'The starting URL and page content were observed.', 'Confirmed'
                refs = [history[0].get('step')]
        matches = []
        for row in history:
            action = (row.get('decision') or {}).get('action')
            label = str(row.get('target_label') or '').lower()
            if ((kind == 'search' and action in ('fill','press','click') and 'search' in label)
                or (kind in ('add','cart') and action == 'click' and re.search(r'add to (cart|bag|basket)', label))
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
                   'cart':('cart_product','product_name')}.get(kind)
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
        objectives.append(dict(expected=expected, status=status, actual=actual, reason_certainty=certainty, steps=refs))
    complete = all(item['status']=='Completed' for item in objectives)
    return dict(verdict='Task Completed' if complete else 'Task Not Completed', objectives=objectives,
                explanation='Every required objective was independently verified.' if complete else
                'One or more required objectives lack confirmation. See the evidence and reason for each stage.')
