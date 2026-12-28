"""Read-only, paired comparison on Milestone 1's Mind2Web fit partition."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from Backend.objective_interpreter import V1 as VERSION, interpret_v1 as interpret
from Backend.objectives import legacy_stages, stages
from Backend.research.grounding import TRAIN, digest
from Backend.research.mind2web_stream import events


def fit_rows(path):
    if digest(path) != TRAIN:
        raise ValueError('Mind2Web training shard differs from the pinned release.')
    with path.open('rb') as stream:
        rows = [meta for meta, action, _ in events(stream) if action is None]
    sites = sorted({row['website'] for row in rows}, key=lambda s: sha256(s.encode()).digest())
    held = set(sites[::5])
    fit = [r for r in rows if r['website'] not in held]
    if len(fit) != 84 or len({r['annotation_id'] for r in fit}) != 84 or len(rows) != 100:
        raise ValueError('Unexpected training split.')
    return fit


def measure(tasks, parser):
    plans = [[k for k, _, _ in parser(text) if k != 'open'] for text in tasks]
    labels = ['unknown' if not p or set(p) == {'other'} else
              'mixed' if 'other' in p else 'typed' for p in plans]
    return labels, dict(tasks=Counter(labels), multi_stage=sum(len(p) > 1 for p in plans),
                        stages=Counter(k for p in plans for k in p))


def compare(rows):
    tasks = [r['confirmed_task'] for r in rows]
    before, baseline = measure(tasks, legacy_stages)
    after, current = measure(tasks, lambda t: stages(t, parser=interpret))
    if baseline['tasks'] != {'unknown':49, 'mixed':2, 'typed':33} or baseline['multi_stage'] != 5:
        raise ValueError('Baseline drift. Recheck Milestone 1 before comparing.')
    outputs = [interpret(t) for t in tasks]
    if outputs != [interpret(t) for t in tasks]:
        raise ValueError('Interpreter is not repeatable.')
    ids = sorted((r['annotation_id'], r['confirmed_task']) for r in rows)
    return dict(interpreter=VERSION, training_sha256=TRAIN,
                paired_sample_sha256=sha256(json.dumps(ids).encode()).hexdigest(),
                sample_size=len(rows), websites=len({r['website'] for r in rows}),
                baseline=baseline, current=current,
                paired_transitions=Counter(f'{a} -> {b}' for a,b in zip(before,after)),
                review_flagged=sum(o['needs_review'] for o in outputs),
                tasks_with_constraints=sum(any(g['constraints'] for g in o['goals']) for o in outputs),
                intents=Counter(g['intent'] for o in outputs for g in o['goals']))


if __name__ == '__main__':
    shard = next((Path(__file__).parent/'data/raw/mind2web').rglob('train_2.json'))
    print(json.dumps(compare(fit_rows(shard)), indent=2, sort_keys=True))
