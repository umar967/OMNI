"""Rebuild the compact task-pattern inventory. No held-out instructions are analyzed."""
from collections import Counter, defaultdict
import json
from pathlib import Path

from Backend.objective_interpreter import V1 as VERSION, interpret_v1 as interpret
from Backend.research.compare_interpreters import compare, fit_rows


def build(shard):
    rows = fit_rows(shard)
    study = compare(rows)
    reference = json.loads(Path(__file__).with_name('interpreter_m3.json').read_text(encoding='utf8'))
    if study != reference:
        raise ValueError('Development sample or interpreter changed. Review the M3 comparison first.')
    patterns = defaultdict(Counter)
    for row in rows:
        goals = interpret(row['confirmed_task'])['goals']
        intents = [g['intent'] for g in goals]
        keys = {'intent:' + k for k in intents if k != 'other'}
        keys.update('pair:' + a + '>' + b for a,b in zip(intents, intents[1:]))
        keys.update('slot:' + key for g in goals for key in g['constraints'])
        patterns[row['domain']].update(keys | {'tasks'})
    return dict(version='mind2web-fit-v1', source='https://huggingface.co/datasets/osunlp/Mind2Web',
                attribution='Deng et al., Mind2Web, NeurIPS 2023',
                license='https://creativecommons.org/licenses/by/4.0/',
                transformation='Distinct tasks per rule-derived pattern within each source domain',
                interpreter=VERSION, split='train_2 fit', sample=study['paired_sample_sha256'],
                training_sha256=study['training_sha256'], domains=dict(patterns))


if __name__ == '__main__':
    path = next((Path(__file__).parent/'data/raw/mind2web').rglob('train_2.json'))
    print(json.dumps(build(path), indent=2, sort_keys=True))
