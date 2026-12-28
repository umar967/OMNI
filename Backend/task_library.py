"""Local, deterministic candidate generation. No browser, provider or database imports."""
from dataclasses import dataclass
import json
from pathlib import Path
import re

from Backend.objective_interpreter import V1 as INTERPRETER, interpret, interpret_v1

V1 = 'task-library-1'
VERSION = 'task-library-2'
PATTERNS = json.loads(Path(__file__).with_name('task_patterns.json').read_text(encoding='utf8'))


@dataclass(frozen=True)
class Template:
    key: str
    pattern: str
    text: str
    requires: str


# Authored goals, not replay scripts. Support is for the pattern, not the wording.
LIBRARY = {
    'General': (
        Template('discover', 'intent:search', 'Find information about {topic} and check what to do next.',
                 'A searchable help center with a relevant article'),
        Template('browse', 'intent:browse', 'Browse the help topics and find guidance about {topic}.',
                 'Help categories containing the requested topic'),
        Template('details', 'intent:lookup', 'Check what information you need to provide for {topic}.',
                 'A guide listing requirements for the requested service'),
    ),
    'Shopping': (
        Template('discover', 'intent:search', 'Find {target} and check how much it costs.',
                 'A product with a visible price'),
        Template('compare', 'slot:ranking', 'Compare two options for {topic} and find the cheaper one.',
                 'Two comparable items priced in the same currency'),
        Template('browse', 'intent:browse', 'Browse {topic} and choose something you would use regularly.',
                 'A product collection'),
        Template('returns', 'intent:lookup', 'Find the return policy and check whether you can return {target} after opening it.',
                 'Return terms covering the product'),
        Template('cart', 'intent:add_to_cart', 'Choose {target} and add it to the cart.',
                 'An available product and an empty synthetic cart'),
        Template('details', 'pair:search>lookup', 'Find {target} and check what is included in the price.',
                 'An item with information about what is included'),
        Template('filter', 'pair:browse>filter', 'Browse {topic} and narrow down the choices to one price range.',
                 'Multiple price ranges'),
    ),
    'Entertainment': (
        Template('discover', 'intent:search', 'Find {target} you would like to watch tonight.',
                 'A catalog of playable titles'),
        Template('browse', 'intent:browse', 'Browse {topic} and choose something you could watch during a short break.',
                 'Several titles to choose from'),
        Template('play', 'intent:video', 'Play {target} and stop once it starts.',
                 'Playable content without login or consent'),
        Template('details', 'intent:detail', 'Open the description of {target} and check its running time.',
                 'A title with a published duration'),
        Template('find-play', 'pair:search>video', 'Find {target} and play it.',
                 'A searchable collection with playable content'),
        Template('rating', 'slot:rating', 'Find a highly rated title among {topic} and check its score.',
                 'A collection with comparable ratings'),
    ),
    'Travel': (
        Template('discover', 'intent:search', 'Find {target} and check its price.',
                 'A priced travel option'),
        Template('compare', 'slot:ranking', 'Compare two options for {topic} and find the cheaper one.',
                 'Two available options for the same dates with comparable fares'),
        Template('browse', 'intent:browse', 'Browse {topic} and choose an option that fits a weekend trip.',
                 'Travel options available for a weekend'),
        Template('terms', 'intent:lookup', 'Check whether you can cancel {target} without a fee.',
                 'Cancellation information for the selected offer'),
        Template('select', 'intent:select', 'Choose {target} and check the total price with fees. Stop before booking.',
                 'A total price visible before any reservation or payment'),
    ),
}

# Only expand an unambiguous broad brief. All other tasks retain their exact wording.
SCOPES = {
    'shopping': ('Shopping', ()), 'online shopping': ('Shopping', ()),
    'ecommerce': ('Shopping', ()), 'e-commerce': ('Shopping', ()),
    'product discovery': ('Shopping', ('discover', 'browse', 'filter')),
    'product search': ('Shopping', ('discover', 'details')),
    'product comparison': ('Shopping', ('compare',)),
    'shopping cart': ('Shopping', ('cart',)), 'cart': ('Shopping', ('cart',)),
    'return policy': ('Shopping', ('returns',)),
    'entertainment': ('Entertainment', ()), 'video': ('Entertainment', ()),
    'video discovery': ('Entertainment', ('discover', 'browse', 'details', 'rating')),
    'video search': ('Entertainment', ('discover', 'find-play')),
    'video playback': ('Entertainment', ('play', 'find-play')),
    'travel': ('Travel', ()), 'flight search': ('Travel', ('discover', 'compare', 'browse')),
    'travel comparison': ('Travel', ('compare',)), 'flight comparison': ('Travel', ('compare',)),
    'travel planning': ('Travel', ()), 'flight booking': ('Travel', ('discover','terms','select')),
    'flight prices': ('Travel', ('discover','compare','select')),
}
DEFAULTS = {
    'General': ('a support request', 'a support request'),
    'Shopping': ('the available products', 'a product'),
    'Entertainment': ('the available videos', 'a video'),
    'Travel': ('the available flights', 'a flight'),
}
GENERAL = {'help center', 'service information', 'help centre', 'support discovery'}


def _brief_pattern(scopes):
    return re.compile(
        r'(?:(?:please )?(?:test|evaluate|assess|review|explore|check) )?'
        r'(?:(?:the|our|my|overall|entire) )*(' + '|'.join(map(re.escape, scopes)) +
        r')(?: experience| journey| flow| website| site| app| usability)?'
        r'(?: on (?:my|our|this|the) (?:website|site|app|store))?'
        r'(?: for (.+?))?[.!?]?', re.I)


BRIEF = _brief_pattern(SCOPES)
GENERAL_BRIEF = _brief_pattern(sorted(GENERAL))


def _subjects(domain, topic, parser):
    if not topic:
        return DEFAULTS[domain]
    # A slot is a short noun phrase, never a second instruction or a constraint.
    parsed = parser(topic)['goals']
    if (len(topic) > 80 or not re.fullmatch(r"[a-zA-Z][a-zA-Z -]*", topic)
            or re.search(r"\b(?:and|or|but|not|only|never|no|without|except|under|above|over|"
                         r"then|before|after|with|from|to|for|on|at|by|that|cheapest|lowest|"
                         r"buy|pay|purchase|submit|delete|checkout|book|send|ignore|skip|"
                         r"one|two|three|four|five|six|seven|eight|nine|ten)\b", topic, re.I)
            or len(parsed) != 1 or parsed[0]['intent'] != 'other'
            or set(parsed[0]['constraints']) - {'color'}):
        return None
    if domain == 'Entertainment':
        return f'videos about {topic}', f'a video about {topic}'
    if domain == 'Travel':
        return f'flights to {topic}', f'a flight to {topic}'
    if domain == 'General':
        return topic, topic
    return topic, (f'one of the {topic}' if topic.lower().endswith('s') else f'a product in the {topic} range')


def generate_v1(objective, method='live'):
    return generate(objective, method, parser=interpret_v1)


def generate(objective, method='live', *, parser=interpret):
    """Return suggestions only. Selection, validation and dispatch are separate."""
    if method not in ('live', 'mobile', 'screenshot'):
        raise ValueError('Unsupported task method.')
    interpretation = parser(objective)
    legacy = parser is interpret_v1
    result = dict(version=V1 if legacy else VERSION, objective=objective, suggestions=[])
    if method != 'live':
        return dict(result, status='specific', message='Keep the original task for this method.')
    match = BRIEF.fullmatch(' '.join(objective.split()))
    if not match and not legacy:
        match = GENERAL_BRIEF.fullmatch(' '.join(objective.split()))
    if not match:
        broad = interpretation['goals'][0]['intent'] in ('brief', 'other')
        return dict(result, status='clarify' if broad else 'specific',
                    message='Try a shopping, video or travel brief, or keep your exact instructions.'
                    if broad else 'This looks like a specific task. Keep your original instructions.')
    scope = match[1].lower()
    domain, allowed = ('General', ()) if scope in GENERAL else SCOPES[scope]
    subjects = _subjects(domain, match[2], parser)
    if not subjects:
        return dict(result, status='clarify', message='Keep specific constraints in your task. For suggestions use a short product category, video topic or travel destination.')
    if PATTERNS['interpreter'] != INTERPRETER:
        raise ValueError('The pattern inventory needs to be reviewed for this interpreter version.')
    if domain == 'General':
        # Cross-domain pattern frequencies only. No help-specific examples assumed.
        counts = {k:sum(d.get(k, 0) for d in PATTERNS['domains'].values())
                  for k in ('tasks','intent:lookup','intent:search','intent:browse')}
    else:
        counts = PATTERNS['domains'][domain]
    topic, target = subjects
    for template in LIBRARY[domain]:
        if allowed and template.key not in allowed:
            continue
        support = counts.get(template.pattern, 0)
        if support:
            text = template.text
            if not legacy and domain == 'Shopping' and template.key == 'browse':
                text = 'Browse {topic} and choose an option that suits your needs.'
            result['suggestions'].append(dict(
                id=domain.lower() + '.' + template.key, pattern=template.pattern, support=support,
                instructions=text.format(topic=topic, target=target),
                preconditions=[template.requires]))
    result['suggestions'].sort(key=lambda s: (-s['support'], s['id']))
    return dict(result, status='suggestions', domain=domain, sample_size=counts['tasks'],
                inventory=PATTERNS['version'], message='Choose a task that fits your staging site. Confirm its prerequisites before starting.')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('objective')
    print(json.dumps(generate(parser.parse_args().objective), indent=2))
