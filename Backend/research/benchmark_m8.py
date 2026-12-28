"""Paired offline comparison. No model calls, site visits or parameter updates."""
from collections import Counter
from hashlib import sha256
import json
import sys

from Backend.objective_interpreter import interpret, VERSION
from Backend.research import benchmark_m7 as old
from Backend.task_library import generate
from Backend.task_selection import rank_for_persona

CURRENT = dict(interpret=interpret, generate=generate, rank_for_persona=rank_for_persona)
BRIEFS = ['Test shopping for backpacks', 'Test travel for Oslo', 'Test video for sailing',
          'Test help center for passport renewal']

# First 20 by hashed ID. Accept a relevant main intent, not every stage.
# Chosen from instructions before comparing model outputs, without human adjudication.
RUBRIC = {
    '9d8f230b':'browse filter', 'b50ce7bf':'search', 'd6545454':'lookup search',
    'e74c6528':'search compare_options', '4aa42fe7':'booking', 'cb1fecfb':'search',
    'f02ef5ca':'lookup search', '292749f0':'search compare_options', '00199892':'search',
    'b60cf528':'search', 'e77dc7d4':'search', '181e41bd':'purchase',
    '4b8fb0aa':'search', '1570a4b7':'search', '7216606d':'search lookup',
    '38093911':'edit social', '5be61758':'search', '0de53aa5':'lookup search',
    'a29533ef':'lookup save detail', '4ff37796':'browse lookup',
}
TOPICS = ['Test video for comedy', 'Test travel for Los Cabos', 'Test shopping for groceries',
          'Test travel for Stockholm', 'Test help center for travel requirements']


def rubric(rows):
    sample = sorted(rows,key=lambda r: sha256(r['annotation_id'].encode()).digest())[:20]
    keys = [r['annotation_id'][:8] for r in sample]
    if keys != list(RUBRIC):
        raise ValueError('Unexpected sample')
    result = {}
    for name, parser in [('before',old.interpret), ('after',interpret)]:
        values = {}
        for k,row in zip(keys,sample):
            intents = [g['intent'] for g in parser(row['confirmed_task'])['goals']]
            values[k] = dict(intents=intents,hit=bool(set(intents) & set(RUBRIC[k].split())))
        result[name] = values
    return result


def first_choices(people, generator, rank):
    output = {}
    for brief in BRIEFS + TOPICS:
        library = generator(brief)
        output[brief] = {}
        for name, persona in people.items():
            choices = rank(library, persona)['suggestions']
            output[brief][name] = choices[0]['id'] if choices else None
    return output


def compare(rows, people, labelled=False):
    transitions = Counter()
    for row in rows:
        text = row['confirmed_task']
        def coverage(parser):
            return all(g['intent'] != 'other' for g in parser(text)['goals'])
        transitions[coverage(old.interpret),coverage(interpret)] += 1
    return dict(before=old.score(rows, people, labelled),
                after=old.score(rows, people, labelled, **CURRENT),
                gained=transitions[False,True], lost=transitions[True,False])


def fresh_rows(rows, previous):
    prior_ids = {r['annotation_id'] for r in previous}
    prior_text = {old.key(r) for r in previous}
    if len(set(r['annotation_id'] for r in rows) - prior_ids) != len(rows):
        raise ValueError('Duplicate or previously used test ID')
    for row in rows:
        key = old.key(row)
        if key not in prior_text:
            prior_text.add(key)
            yield row


def main():
    people = dict(old.profiles())
    folder = old.ROOT/'data/raw/mind2web'
    fit, dev, official = old.partitions(folder)
    archive = next(folder.rglob('test.zip'))
    rows = []
    for i in range(3):
        with old.member_stream(archive, f'test_task/test_task_{i}.json') as stream:
            rows.extend(old.read(stream))
    if len(rows) != 252:
        raise ValueError('Incomplete test_task')
    previous = fit + dev + official
    fresh = list(fresh_rows(rows,previous))
    seen = {r['website'] for r in previous}
    unseen = [r for r in fresh if r['website'] not in seen]
    replay = json.loads((old.ROOT/'benchmark_m7.json').read_text(encoding='utf8'))
    validation = compare(dev,people,True)
    website = compare(official,people)
    if (validation['before'] != replay['validation'] or website['before'] != replay['test_website']
            or old.controlled(people) != replay['controlled']):
        raise ValueError('Milestone 7 baseline drift')
    return dict(version=VERSION, archive=old.TEST, train=old.TRAIN,
                excluded=len(rows)-len(fresh), profiles=list(people),
                sample=sha256(json.dumps(sorted(r['annotation_id'] for r in fresh)).encode()).hexdigest(),
                validation=validation, test_website=website, test_task=compare(fresh,people),
                new_sites_subset=compare(unseen,people), rubric=rubric(fresh),
                controlled=dict(before=replay['controlled'],after=old.controlled(
                    people,generate=generate,rank_for_persona=rank_for_persona)),
                briefs=dict(before=first_choices(people,old.generate,old.rank_for_persona),
                            after=first_choices(people,generate,rank_for_persona)))


if __name__ == '__main__':
    def offline(event, args):
        if event.startswith('socket.'):
            raise RuntimeError('Network disabled during benchmark')
    sys.addaudithook(offline)
    print(json.dumps(main(), indent=2, sort_keys=True))
