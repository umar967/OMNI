"""Dashboard review plans. Only server-created checks can reference verifier results."""
import re
from uuid import uuid4

from Backend.objectives import stages


EVIDENCE = {
    'open': 'Initial navigation and page observation',
    'search': 'Submitted query and matching results',
    'detail': 'Destination and matching page details',
    'video': 'Requested video identity and playback progress',
    'inspect': 'Relevant product listings',
    'compare': 'Comparable prices across relevant options',
    'product': 'Selected product details',
    'add': 'Matching cart change',
    'addition': 'Matching cart change',
    'cart': 'Cart line identity and quantity',
    'quantity': 'Cart line identity and quantity',
}


CHECKS = {
    'open': ('Starting page availability', 'The requested page loads and displays readable content.'),
    'search': ('Search result relevance', 'The submitted query matches the request and relevant results appear.'),
    'detail': ('Destination accuracy', 'The destination shows details matching the selected item.'),
    'video': ('Video identity and playback', 'The player identifies the requested video and its playback time advances. A thumbnail or play button alone is insufficient.'),
    'inspect': ('Product relevance', 'The visible options match the requested product.'),
    'compare': ('Price comparison accuracy', 'Comparable prices support the requested ranking.'),
    'product': ('Product page identity', 'The destination and visible details identify the selected product.'),
    'add': ('Cart update feedback', 'The cart shows a change for the requested item.'),
    'addition': ('Cart update feedback', 'The cart shows a change for the requested item.'),
    'cart': ('Cart contents', 'The cart lists the requested product and quantity.'),
    'quantity': ('Cart quantity accuracy', 'The cart line shows the requested quantity for the correct item.'),
}
REVIEW_TITLES = {
    'lookup': 'Answer relevance', 'filter': 'Filter accuracy', 'sort': 'Result ordering',
    'select': 'Selection persistence', 'browse': 'Collection relevance',
    'compare_options': 'Comparison consistency', 'boundary': 'Task boundaries',
    'brief': 'Outcome clarity', 'account': 'Account access cues', 'purchase': 'Purchase information',
    'booking': 'Availability and reservation details', 'save_list': 'Saved item identity',
    'form_entry': 'Field clarity and input feedback',
}


MANUAL = {
    'lookup': 'Check whether the recorded content answers the question. Cite the relevant passage.',
    'filter': 'Check the active filters and whether displayed results satisfy them.',
    'sort': 'Compare the requested ordering with the visible sequence of results.',
    'select': 'Inspect the selected option and whether the selection persisted.',
    'browse': 'Check whether the displayed collection matches the requested scope.',
    'compare_options': 'Compare eligible options on the same basis. Record gaps in coverage.',
    'boundary': 'Check that the journey respected the stated restriction.',
    'brief': 'The recorded journey shows a relevant result and makes the next step clear.',
    'account': 'Inspect the available account flow only up to the permission boundary.',
    'purchase': 'Review available product information without placing an order.',
    'booking': 'Inspect available options without confirming a reservation.',
    'save_list': 'Check the requested list and item identity. Do not assume a cart change.',
    'form_entry': 'Inspect the intended field using only permitted synthetic data.',
}


def focus(task):
    if re.search(r'\b(cart|basket|checkout)\b', task, re.I):
        return 'cart', 'Product and quantity are clear before adding', 'Cart feedback identifies the item and updated count'
    if re.search(r'\b(play|watch|video)\b', task, re.I):
        return 'playback', 'Titles distinguish similar videos', 'Playing, paused and buffering states are distinguishable'
    if re.search(r'\b(account|register|sign ?up|login|log in|password)\b', task, re.I):
        return 'account access', 'Required fields and password rules are visible', 'Sign-in and registration actions are distinct'
    if re.search(r'\b(search|find)\b', task, re.I):
        return 'search', 'Search controls are recognizable', 'The query and matching results are easy to distinguish'
    return 'task', 'The next action has a descriptive label', 'Current location and available next steps are clear'


def build_cases(task, person, method):
    cases = []
    context, first, feedback = focus(task)
    skill = person.get('technical_skill') or person.get('technical_level', 'moderate')
    expert = skill == 'advanced'
    target = task[:350]
    source = {'live': 'Recorded journey', 'mobile': 'Calculator taps and result',
              'screenshot': 'Uploaded image only'}[method]

    def add(title, expected, *, priority='Required', evidence=source, **binding):
        cases.append(dict(id=uuid4().hex, title=title[:500].strip(), expected=expected[:2000].strip(),
                          selected=True, priority=priority, evidence=evidence,
                          verification='Recorded evidence' if binding else 'Human review',
                          **binding))

    if method == 'live':
        for n, (kind, expected, subject) in enumerate(stages(task), 1):
            if n > 28:
                raise ValueError('Split this task into smaller plans (28 objectives maximum).')
            base = kind.removeprefix('review_')
            title, behavior = CHECKS.get(base, (REVIEW_TITLES.get(base, 'Outcome evidence'),
                                              MANUAL.get(base, 'The recorded result matches the requested outcome.')))
            if base == 'video' and re.search(r'\bepisode\b', expected, re.I):
                title = 'Episode identity and playback'
                behavior = ('The player shows the requested series and episode, and playback time advances. '
                            'A series page, trailer or static player alone is insufficient.')
            if isinstance(subject, tuple):
                title += f' — {subject[1]} × {subject[0]}'
            elif subject and base in CHECKS:
                behavior += f' Match against “{subject}”.'
            proof = EVIDENCE.get(kind)
            if not proof or len(expected) > 500:
                add(title, behavior)
                continue
            add(title, behavior, evidence=proof, objective_id=f'objective-{n}', objective_text=expected)
    elif method == 'mobile':
        from Backend.mobile.calculator import arithmetic
        keys, result = arithmetic(task)
        context, first, feedback = 'calculator', 'Operator labels are recognizable', 'The final result is distinct from the formula'
        add('Enter the expression', 'Acknowledged taps match ' + ' '.join(keys[:-1]), keys=keys[:-1])
        add('Evaluate the expression', 'The final display reads ' + result, keys=keys, result=result)
    else:
        add(f'Locate the starting point for {target}', 'A relevant entry control is visible in this image.')
        add(f'Check {context} labels', first)
        add(f'Check {context} cues', feedback)

    angle = 'Efficiency' if expert else 'Discoverability'
    cue = feedback if expert else first
    if method == 'live' and context == 'playback' and re.search(r'\bepisode\b', task, re.I):
        cue = ('The requested episode is reachable without repeated searches or backtracking' if expert else
               'The series title, episode number and play control are easy to tell apart')
    add(f'{angle} for {person["name"]}: {context}', f'{cue}. Check the recorded steps for confusion or retries.',
        priority='High')
    criteria = person.get('criteria') or ['Clear task feedback']
    words = set(re.findall(r'\w{4,}', (task + ' ' + context + ' ' + cue).lower()))
    criterion = max(criteria, key=lambda c: len(words.intersection(c.lower().split())))
    add(f'{person["name"]}: {criterion}', f'Assess “{criterion}” using a visible cue or recorded interaction. Mark insufficient evidence if neither is available.',
        priority='Review')
    return cases


def update_cases(saved, edits):
    previous = {c['id']: c for c in saved}
    if len({c.id for c in edits}) != len(edits):
        raise ValueError('Each case must have a unique ID.')
    output = []
    for edit in edits:
        old = previous.get(edit.id)
        if old and (old['title'], old['expected']) == (edit.title, edit.expected):
            output.append(dict(old, selected=edit.selected))
        else:
            output.append(dict(edit.model_dump(), verification='Human review', priority='Custom'))
    return output


def case_results(cases, report):
    ledger = {o['id']: o for o in report.get('objective_report', {}).get('objectives', [])}
    results = []
    for case in cases:
        if not case['selected']:
            continue
        status, reason, steps = 'Unverified', 'Requires human review of the available evidence.', []
        objective = ledger.get(case.get('objective_id'))
        if objective and objective['expected'] == case.get('objective_text', case['title']):
            status = {'Completed': 'Passed', 'Not completed': 'Failed', 'Blocked': 'Blocked',
                      'Not attempted': 'Not attempted'}.get(objective['status'], 'Unverified')
            reason, steps = objective['actual'], objective['steps']
        elif 'keys' in case:
            taps, keys = report.get('taps', []), case['keys']
            reason = 'Acknowledged taps: ' + (' '.join(taps) or 'none')
            if not taps:
                status = 'Not attempted'
            elif taps[:len(keys)] != keys[:len(taps)]:
                status = 'Failed'
            elif len(taps) >= len(keys):
                if 'result' not in case:
                    status = 'Passed'
                elif report.get('display'):
                    status = 'Passed' if report['display'] == case['result'] else 'Failed'
                    reason += '. Display: ' + report['display']
        results.append(dict(id=case['id'], title=case['title'], expected=case['expected'],
                            status=status, reason=reason, steps=steps))
    return results
