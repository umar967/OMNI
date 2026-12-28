"""Deterministic English task interpretation. Standard library only, no I/O."""
from dataclasses import asdict, dataclass
import re

V1 = 'rules-en-1'
VERSION = 'rules-en-2'

# The first matching phrase wins. Avoid treating every imperative as a known goal.
RULES = {
    'brief': r'test|evaluate|assess|review the usability of',
    'boundary': r"do not|don't|never|stop before|without",
    'account': r'sign up|sign in|log in|register for|create an? account|reset (?:my |the )?password',
    'cart_change': r'remove|change the quantity of|update the quantity of',
    'compare_options': r'compare',
    'filter': r'filter(?: by)?|narrow down',
    'sort': r'sort(?: by)?|order by',
    'select': r'select|choose|pick',
    'lookup': r'find out|look up|check(?: whether| if)?|verify|confirm|learn about|read|what(?: is| are)?|when is|where is|how much is',
    'search': r'search(?: for)?|find|look for|locate',
    'browse': r'show(?: me)?|browse|view|display|list|explore|see',
    'detail': r'open|navigate to|visit|go to',
    'video': r'play|watch',
    'purchase': r'buy|purchase|order',
    'booking': r'book|reserve|make a reservation for|schedule',
    'track': r'track',
    'edit': r'edit|update|rename',
    'social': r'follow|repost|share',
    'notification': r'notify me about|set an alert for',
    'save': r'save|bookmark|download',
    'form_entry': r'fill in|enter|type',
    'calculate': r'calculate|compute|multiply|divide',
}
PATTERNS = [(name, re.compile(rf'^(?:{pattern})\s+(.+)$', re.I)) for name, pattern in RULES.items()]
VERBS = '|'.join([*RULES.values(), 'add', 'put', 'place', 'please'])
SEPARATOR = re.compile(
    rf'(?:[.;!?]\s+|\s+and then\s+|\s+then\s+|(?:,\s*|\s+and\s+)(?=(?:{VERBS})\b))', re.I)
QUOTED = re.compile(r'''"[^"]*"|“[^”]*”|(?<!\w)'[^']*'(?!\w)''')
PREFIX = re.compile(r"^(?:(?:please|can you|could you|i want to|i need to|i'd like to)\s+)+", re.I)
NUMBERS = dict(zip('one two three four five six seven eight nine ten'.split(), range(1, 11)))
COUNT = r'(?:[1-9][0-9]{0,3}|' + '|'.join(NUMBERS) + ')'
CART = re.compile(r'(?:add|put|place) (.+?) (?:to|in|into) (?:(?:the|my|a) )?(?:shopping )?(?:cart|bag|basket)', re.I)
SAVE_LIST = re.compile(r'(?:add|put|save) (.+?) (?:to|on|in) (?:(?:the|my|a) )?(wish ?list|watch ?list|favou?rites|reading list|playlist)', re.I)
CONSTRAINTS = {
    'ranking': r'\b(?:cheapest|most expensive|lowest[ -]price[d]?|highest[ -]price[d]?|best rated|price low to high|ascending|descending)\b',
    'size': r'\bsize\s+(?:\d+(?:\.\d+)?|xxl|xl|xs|small|medium|large|[sml])\b',
    'color': r'\b(?:red|black|white|green|blue|yellow|orange|brown|purple|gr[ea]y|pink|silver|gold)\b',
    'feature': r'\b(?:bluetooth(?:\s+\d+(?:\.\d+)?)?|non[ -]?stop|refundable|free shipping)\b',
    'date': r'\b(?:today|tomorrow|(?:this |next )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|\d{4}-\d{2}-\d{2})\b',
    'rating': r'\b(?:rated|rating(?: of)?)\s+\d+(?:\.\d+)?(?:\s*(?:to|-)\s*\d+(?:\.\d+)?)?',
    'exclusion': r"\b(?:excluding|except|without|do not|don't|never|stop before|not)\s+[^,;]+",
}
SENSITIVE = {'account', 'purchase', 'booking', 'edit', 'social', 'notification', 'form_entry', 'save_list'}
BOUNDS = {'under':'lt', 'below':'lt', 'less than':'lt', 'over':'gt', 'above':'gt',
          'more than':'gt', 'at most':'lte', 'up to':'lte', 'no more than':'lte',
          'maximum of':'lte', 'within':'lte', 'at least':'gte'}
LIMIT = re.compile(r'\b(' + '|'.join(BOUNDS) + r')\s*(rs\.?|usd|pkr|eur|gbp|[$\u00a3\u20ac])?\s*'
                   r'(\d+(?:,\d{3})*(?:\.\d+)?)(?!\d)(?:\s*(dollars|pkr|usd|rupees|euros))?', re.I)
DOMAINS = {
    'shopping': r'cart|basket|checkout|shopping|shop|products?|shoes|headphones|buy|purchase',
    'travel': r'flights?|hotels?|airfare|nonstop|airports?|trains?',
    'media': r'video|play|watch|highlights|movies?|songs?',
    'account': r'account|password|login|sign in|sign up',
    'support': r'polic(?:y|ies)|faq|support|help|refunds?',
    'calculator': r'calculate|multiply|divide',
}


@dataclass(frozen=True)
class Goal:
    intent: str
    text: str
    subject: str
    constraints: dict
    depends_on: int | None
    review: str = ''


def clauses(text, separator=SEPARATOR):
    # Hide punctuation and verbs in titles without changing source offsets.
    masked = QUOTED.sub(lambda m: '_' * len(m[0]), text)
    masked = re.sub(r'(?i)\b(?:rs|dr|mr|ms|st|vs)\.', lambda m: m[0][:-1] + '_', masked)
    start = 0
    for match in separator.finditer(masked):
        if part := text[start:match.start()].strip(' ,.;'):
            yield part
        start = match.end()
    if part := text[start:].strip(' ,.;'):
        yield part


def classify(clause, index):
    body = PREFIX.sub('', clause).strip()
    masked = QUOTED.sub(lambda m: '_' * len(m[0]), body)
    slots = {}
    for key, pattern in CONSTRAINTS.items():
        values = re.findall(pattern, masked, re.I)
        if values:
            slots[key] = values
    for match in LIMIT.finditer(masked):
        unit = match[2] or match[4]
        # Avoid assuming a bare numeric limit is a price.
        key = 'price' if unit else 'numeric_limit'
        slots.setdefault(key, []).append(dict(text=match[0], operator=BOUNDS[match[1].lower()],
                                              amount=match[3].replace(',', ''), unit=unit))
    route = re.search(r'\bfrom ([\w -]{1,60}?) to ([\w -]{1,60}?)(?= (?:on|next|this|tomorrow|today|with|for|under)\b|[,.?!]|$)', masked, re.I)
    if route:
        slots.update(origin=route[1], destination=route[2])
    depends = index - 1 if index > 1 else None
    reason = ''
    kind, subject = 'other', body
    cart = CART.fullmatch(body)
    if saved := SAVE_LIST.fullmatch(body):
        kind, subject = 'save_list', saved[1]
        slots['collection'] = saved[2]
    elif re.fullmatch(r'(?:sign up|log in|sign in|create an? account|reset (?:my |the )?password)', body, re.I):
        kind = 'account'
    elif cart:
        kind, subject = 'add_to_cart', cart[1]
        items = []
        for item in re.split(rf'\s+and\s+(?={COUNT}\s)', subject, flags=re.I):
            m = re.fullmatch(rf'({COUNT})\s+(.+)', item, re.I)
            if re.fullmatch(COUNT, item, re.I):
                qty = int(item) if item.isdigit() else NUMBERS[item.lower()]
                items.append(dict(product=None, quantity=qty))
                reason = 'Confirm the referenced product before verifying quantity.'
            elif not m:
                if re.match(r'^[+-]?\d', item):
                    reason = 'Clarify the quantity and product.'
                items.append(dict(product=item, quantity=None))
            else:
                quantity = int(m[1]) if m[1].isdigit() else NUMBERS[m[1].lower()]
                items.append(dict(product=m[2], quantity=quantity))
        slots['items'] = items
    elif re.fullmatch(r'open the (?:starting )?(?:website|site)', body, re.I):
        kind, subject = 'start', ''
    else:
        for name, pattern in PATTERNS:
            if match := pattern.match(body):
                kind, subject = name, match[1]
                break
    if kind == 'other':
        reason = 'Unrecognized instruction. Clarify the intended result.'
    elif kind == 'brief':
        reason = 'Define a specific user goal for this broad testing brief.'
    elif kind == 'boundary' or 'exclusion' in slots:
        reason = 'Preserve the exclusion or stop condition. Confirm its scope.'
    elif kind in SENSITIVE:
        reason = 'Check the permission boundary. Recognition does not authorize a submission.'
    elif re.fullmatch(r'(?:it|them|that one|the same)', subject, re.I):
        reason = 'Identify the referenced item.'
    elif re.search(r'\bor\b', masked, re.I):
        reason = 'Confirm which alternative is intended.'
    if kind == 'add_to_cart' and not reason:
        if any(i['quantity'] is None for i in slots['items']) and len(slots['items']) > 1:
            reason = 'Confirm the quantity for each item.'
        elif any(k in slots for k in ('price', 'numeric_limit', 'feature', 'size', 'exclusion')):
            reason = 'Check item constraints separately from the cart count.'
    return Goal(kind, clause, subject, slots, depends, reason)


def _interpret(instruction, version, classifier, separator):
    if not isinstance(instruction, str) or not instruction.strip() or len(instruction) > 10000:
        raise ValueError('Enter a task of 1 to 10000 characters.')
    text = ' '.join(instruction.split())
    goals = [classifier(part, i) for i, part in enumerate(clauses(text, separator), 1)]
    if not goals:
        goals = [classifier(text, 1)]
    domains = [name for name, pattern in DOMAINS.items() if re.search(rf'\b(?:{pattern})\b', text, re.I)]
    return dict(version=version, original=instruction, domains=domains, goals=[asdict(g) for g in goals],
                needs_review=any(g.review for g in goals))


def interpret_v1(instruction):
    return _interpret(instruction, V1, classify, SEPARATOR)


# Keep the original grammar runnable for paired historical studies.
EXTRA_VERBS = r'rent|hire|retrieve|manage|access|get|request|arrange|check[ -]in|look up|inspect|show me|look at'
EXTENDED_SEPARATOR = re.compile(SEPARATOR.pattern.replace(VERBS, VERBS + '|' + EXTRA_VERBS), re.I)
MONTH = r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
DAY = r'(?:3[01]|[12]\d|0?[1-9])(?:st|nd|rd|th)?'
CALENDAR = rf'\b(?:{MONTH} {DAY}|{DAY} {MONTH})(?:,? \d{{4}})?\b|\b(?:this|next) weekend\b'
INVERTED_CART = re.compile(r'(?:add|put|place) (?:to|in|into) (?:(?:my|the|a) )?(?:shopping )?(?:bag|basket|cart):? (.+)', re.I)
RESERVATION = r'(?:reservations?|bookings?|itinerar(?:y|ies)|trips?|flight details)'
RECOGNIZERS = [
    ('account', r'(?:browse |start |complete |online )?check[ -]in(?: online)?(?: |$)'),
    ('lookup', rf'(?:retrieve|manage|access|view|show|look up|find|check|get) (?:me )?(?:(?:my|the|an?|existing|flight|hotel) )*{RESERVATION}\b'),
    ('booking', r'(?:(?:rent|hire) (?:an? |the )?(?:rental )?(?:cars?|vehicles?|vans?|rooms?)|(?:arrange|request|make) (?:an? |the )?(?:new )?(?:appointments?|reservations?|rentals?))\b'),
    ('booking', r'(?:get|obtain|request|secure) (?:me )?(?:(?:[\w-]+) ){0,6}(?:tickets?|passes|seats?|flights?|appointments?)\b'),
    ('search', r'(?:show(?: me)?|list|display|view) .*\b(?:near(?:by)?|closest|nearest|within|playing|showtimes?)\b'),
    ('lookup', r'(?:tell me|give me information about|look into|inspect|how (?:do|can|much|many)|where (?:can|do)|when (?:does|are)) '),
    ('search', r'(?:seek|run a search for|do a search for|search up|bring up|look for|i am looking for|i want to find) '),
    ('browse', r'(?:look at|take a look at|go through|browse through) '),
]
LOCATION = r'\b(?:near|in|at|to) ([A-Za-z][\w.-]*(?: [A-Z][\w.-]*){0,3}|\d{5})(?= (?:on|from|for|during|next|this|today|tomorrow|within|in|at|under|between|and)\b|[,.;?!]|$)'


def extended_goal(text, index):
    body = PREFIX.sub('', text).strip()
    masked = QUOTED.sub(lambda m: '_' * len(m[0]), body)
    cart = INVERTED_CART.fullmatch(masked)
    if cart:
        # Reuse all existing item, quantity, exclusion and review checks.
        goal = classify('Add ' + body[cart.start(1):] + ' to the cart', index)
    else:
        goal = classify(text, index)
    kind, subject, reason = goal.intent, goal.subject, goal.review
    slots = goal.constraints
    if kind not in ('boundary','brief','add_to_cart','save_list'):
        for intent, pattern in RECOGNIZERS:
            if re.match(pattern, masked, re.I):
                kind, subject = intent, body
                # Alternate phrasing is never sufficient for automatic verification.
                reason = 'Review the target and permission boundary before proceeding.'
                break
    dates = [m[0] for m in re.finditer(CALENDAR, masked, re.I)]
    if dates:
        slots.setdefault('date', []).extend(dates)
    # "from April 9 to April 15" is a date range, never a travel route.
    if 'origin' in slots and any(re.fullmatch(rf'(?:{CALENDAR}|{CONSTRAINTS["date"]})', slots[k], re.I)
                                 for k in ('origin', 'destination')):
        del slots['origin'], slots['destination']
    if kind in ('booking','search','lookup','browse','filter','add_to_cart'):
        if match := re.search(r'\b(?:zip(?: code)?|postal code)[: ]+(\d{5}(?:-\d{4})?)\b', masked, re.I):
            slots['postal_code'] = match[1]
        if not slots.get('destination'):
            places = [m[1] for m in re.finditer(LOCATION, masked)
                      if (m[1][0].isupper() or m[1].isdigit()) and m[1] not in slots.get('date', [])]
            if places:
                slots['location'] = places
        counts = re.findall(rf'\b{COUNT} (?:adults?|children|child|infants?|guests?|tickets?|seats?|rooms?|passengers?)\b', masked, re.I)
        if counts:
            slots['party'] = counts
    if kind == 'add_to_cart' and not reason and (dates or 'location' in slots or 'postal_code' in slots):
        reason = 'Verify the date or location separately from cart quantity.'
    return Goal(kind, text, subject, slots, goal.depends_on, reason)


def interpret(instruction):
    return _interpret(instruction, VERSION, extended_goal, EXTENDED_SEPARATOR)
