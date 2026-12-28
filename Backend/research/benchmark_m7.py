"""Offline task-selection evaluation. No providers, browser visits or model fitting."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from Backend.capabilities import prioritize
from Backend.objective_interpreter import interpret_v1 as interpret
from Backend.persona_engine.resolver import resolve_persona
from Backend.research.grounding import TRAIN, TEST, digest, member_stream
from Backend.research.mind2web_stream import events
from Backend.task_library import generate_v1 as generate, PATTERNS
from Backend.task_selection import rank_v1 as rank_for_persona, V1 as VERSION

ROOT = Path(__file__).resolve().parent

# Independently authored acceptable primary intent families for the 16 M1
# validation examples. Membership is a coarse check, not full task correctness.
LABELS = {
    '112459f9': 'account form_entry', '2cdee3d3': 'search', '330d5618': 'lookup browse',
    '36ab5d78': 'search lookup', '401c4e6f': 'booking', '642ac4f9': 'search filter',
    '66d12284': 'purchase', '6b831239': 'lookup browse', '779cec8e': 'search',
    'b28e6a37': 'booking', 'b7cee0c0': 'lookup account', 'c44cfc8c': 'calculate',
    'cc643c1f': 'search lookup compare_options', 'ccf98191': 'add_to_cart',
    'ee22220c': 'booking purchase', 'fb7741f6': 'search',
}


def profiles():
    for name in ('first_time_user', 'power_user', 'low_tech_user'):
        yield name, json.loads((ROOT.parent/'personas'/f'{name}.json').read_text(encoding='utf8'))
    for name, nav in [('browser', {'strategy':'browse_first'}),
                      ('filter_user', {'filtering':'prefer'}),
                      ('searcher', {'strategy':'search_first', 'filtering':'avoid'})]:
        yield name, {'profile': {'name': name, 'description':'Offline planning fixture',
                                 'technical_experience':'intermediate', 'website_familiarity':'first_visit',
                                 'navigation':nav}, 'provenance':{'origin':'custom'}}


def read(stream):
    return [m for m,a,_ in events(stream) if a is None]


def key(row):
    return ' '.join(row['confirmed_task'].casefold().split())


def partitions(folder):
    shard, archive = [next(folder.rglob(n)) for n in ('train_2.json', 'test.zip')]
    if digest(shard) != TRAIN or digest(archive) != TEST:
        raise ValueError('Mind2Web checksum mismatch')
    with shard.open('rb') as stream:
        rows = read(stream)
    held = set(sorted({r['website'] for r in rows}, key=lambda s: sha256(s.encode()).digest())[::5])
    fit = [r for r in rows if r['website'] not in held]
    pairs = sorted((r['annotation_id'],r['confirmed_task']) for r in fit)
    if sha256(json.dumps(pairs).encode()).hexdigest() != PATTERNS['sample']:
        raise ValueError('Task library split mismatch')
    validation = [r for r in rows if r['website'] in held]
    if len(validation) != 16 or {r['annotation_id'][:8] for r in validation} != set(LABELS):
        raise ValueError('Validation labels mismatch')
    official = []
    for i in range(2):
        with member_stream(archive, f'test_website/test_website_{i}.json') as stream:
            official.extend(read(stream))
    if len(official) != 177:
        raise ValueError('Incomplete test split')
    seen = set()
    for group in (fit, validation, official):
        if seen.intersection(r['website'] for r in group):
            raise ValueError('Website overlap')
        seen.update(r['website'] for r in group)
    if len({r['annotation_id'] for r in rows + official}) != len(rows + official):
        raise ValueError('Duplicate IDs')
    return fit, validation, official


def score(rows, people, labelled=False, *, interpret=interpret, generate=generate, rank_for_persona=rank_for_persona):
    counts, domains, labels = Counter(), {}, {}
    for row in rows:
        text = row['confirmed_task']
        parsed = interpret(text)
        intents = [g['intent'] for g in parsed['goals']]
        library = generate(text)
        bucket = domains.setdefault(row['domain'], Counter())
        for group in (counts,bucket):
            group['tasks'] += 1
            group[library['status']] += 1
            group['fully_typed'] += int('other' not in intents)
            group['needs_review'] += int(parsed['needs_review'])
        if labelled:
            prefix = row['annotation_id'][:8]
            labels[prefix] = dict(intents=intents, hit=bool(set(intents) & set(LABELS[prefix].split())))
        for p in people.values():
            result = rank_for_persona(library, p)
            counts['preserved'] += int(result['objective'] == text)
            counts['repeatable'] += int(result == rank_for_persona(generate(text),p))
    return dict(counts=counts, domains=domains, sites=len({r['website'] for r in rows}), labels=labels)


# Synthetic briefs and site conditions. The last column is the fixture's
# feasible goal set, never passed to the planner. No observed human preferences.
CASES = [
    ('Single priced item', 'Test shopping for raincoats', 'priced_products', 'discover'),
    ('Comparison table', 'Test shopping for tablets', 'same_currency_options', 'compare'),
    ('Returns page', 'Test shopping for boots', 'returns_link', 'returns'),
    ('Filterable collection', 'Test shopping for notebooks', 'products price_filter', 'browse filter'),
    ('Catalog behind menu', 'Test shopping for backpacks', 'navigation', 'browse cart'),
    ('Playable clip', 'Test video for pottery', 'video', 'play'),
    ('Searchable player', 'Test video for sailing', 'video search', 'play find-play'),
    ('Titles behind menu', 'Test video for astronomy', 'navigation', 'discover browse'),
    ('Fare table', 'Test travel for Lisbon', 'same_currency_fares', 'compare'),
    ('Terms page', 'Test travel for Nairobi', 'cancellation_link', 'terms'),
    ('Dated itineraries', 'Test travel for Oslo', 'flight_options date_input', 'browse'),
    ('Fares behind form', 'Test travel for Seoul', 'forms', 'discover compare'),
]


def controlled(people, *, generate=generate, rank_for_persona=rank_for_persona):
    results, totals = {}, Counter()
    for title, brief, signals, eligible in CASES:
        library = generate(brief)
        page = prioritize(library, {'signals':dict.fromkeys(signals.split(),1)})
        choices = {}
        for name, person in people.items():
            versions = dict(library=library, signals=page, personalized=rank_for_persona(page,person))
            for method, result in versions.items():
                ids = [s['id'].split('.')[1] for s in result['suggestions']]
                if not ids or not set(eligible.split()) <= set(ids):
                    raise ValueError(f'Fixture incompatible with library: {brief}')
                totals[method] += int(ids[0] in eligible.split())
                if method == 'personalized':
                    choices[name] = ids[0]
                    totals['top_three'] += int(bool(set(ids[:3]) & set(eligible.split())))
                    totals['changed'] += int(ids[0] != choices['signals'])
                    totals['repeatable'] += int(result == rank_for_persona(page,person))
                else:
                    choices[method] = ids[0]
        results[title] = choices
    return dict(cases=results, totals=totals, trials=len(CASES)*len(people))


def main():
    people = dict(profiles())
    for p in people.values():
        resolve_persona(p).require_supported()
    fit, dev, test = partitions(ROOT/'data/raw/mind2web')
    seen = {key(r) for r in fit}
    validation = [r for r in dev if key(r) not in seen]
    seen.update(map(key,dev))
    official = [r for r in test if key(r) not in seen]
    return dict(policy=VERSION, train=TRAIN, archive=TEST, profiles=list(people),
                excluded=[len(dev)-len(validation),len(test)-len(official)],
                validation=score(validation,people,True), test_website=score(official,people),
                controlled=controlled(people))


if __name__ == '__main__':
    def offline(event, args):
        if event.startswith('socket.'):
            raise RuntimeError('Network disabled during benchmark')
    sys.addaudithook(offline)
    print(json.dumps(main(), indent=2, sort_keys=True))
