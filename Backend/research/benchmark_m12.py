"""Local dashboard experiment with a prompt-only, click-only simulated decision maker."""
from contextlib import ExitStack
import argparse
import json
from unittest.mock import patch
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace

from .benchmark_m9 import ROOT, CASES, Script, field, setup, visit
from .m9_sites import PAGES, FLIGHTS


def challenges(stack):
    cards = ''.join(f'<article class="product-card"><h2>{name}</h2>'
                    f'<span class="price">${price}</span><a href="/{slug}">Open {name}</a></article>'
                    for name,price,slug in [('Linen tote',26,'linen'),('Canvas satchel',51,'canvas')])
    stack.enter_context(patch.dict(PAGES, {
        '/bags':'<h1>Bags</h1>'+cards,
        '/linen':'<h1>Linen tote</h1><p class="price">$26</p>',
        '/canvas':'<h1>Canvas satchel</h1><p class="price">$51</p>',
        '/offers':FLIGHTS.replace('USD 92','USD 178').replace('/fare','/high'),
        '/high':'<h1>North 103</h1><aside>Economy · USD 178 including taxes.</aside>',
    }))
    return [
        ('linen','first_time_user','/bags','Check the price of Linen tote',None,[], '$26',''),
        ('canvas','browser','/bags','Check the price of Canvas satchel',None,[], '$51',''),
        ('reversed','power_user','/offers','Test travel for Oslo','travel.compare',[], 'USD 145 including taxes',''),
    ]


def words(text):
    return {w.rstrip('s') for w in re.findall('[a-z]{3,}', text.lower())
            if w not in {'the','and','for','one','what','how','with','from','two'}}


def choose(persona, controls, seen):
    task = words(persona['task'])
    preferences = words(' '.join(persona.get('behavior_preferences', [])))
    ranked = []
    for control in controls:
        label = control.get('name', '')
        tokens = words(label)
        if not tokens or label in seen or not control.get('enabled', True):
            continue
        if tokens & {'delete','pay','checkout','buy','submit','order','remove','subscribe','login'}:
            continue
        if 'add' in tokens and 'add' not in task:
            continue
        score = 4 * len(task & tokens)
        if tokens & {'detail','view','open','learn','more','explore'}:
            score += 2
        if tokens & {'economy','budget','basic'} and 'cheaper' in task:
            score += 2
        if tokens & {'filter','range'} and not task & {'range','filter','narrow'}:
            continue
        if score:
            ranked.append((score, len(tokens & preferences), -len(tokens), control))
    if ranked:
        best = max(ranked, key=lambda r:r[:3])[-1]
        if sum(c.get('name') == best['name'] for c in controls) == 1:
            return best


class Explorer(Script):
    def __init__(self):
        self.calls = 0
        self.errors = []
        self.trace = []
        self.comment = 'I would prefer a short summary of what changed after my last click.'

    def respond(self, prompt):
        if 'CURRENT VIEWPORT: ' in prompt:
            controls = field(prompt,'CURRENT VIEWPORT: ')['controls']
            target = choose(field(prompt,'PERSONA: '), controls, self.trace)
            reply = dict(action='stop',target=-1,value='',reason='No new relevant choice',area='Visit')
            if target and len(self.trace) < 6:
                self.trace.append(target['name'])
                reply.update(action='click',target=target['id'],reason=target['name'])
        else:
            after = [e for e in field(prompt,'Feedback excerpt catalog: ') if e['phase']=='after']
            item = dict(comment=self.comment)
            if after:
                e = after[-1]
                item.update(steps=[e['step']],evidence=e['excerpt'],evidence_id=e['id'])
            reply = dict(persona_feedback=dict(overall_impression=item))
        return SimpleNamespace(text=json.dumps(reply))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--challenge',action='store_true')
    challenge = parser.parse_args().challenge
    with ExitStack() as stack:
        workspace = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        root = ROOT/'generated'/'m12'
        root.mkdir(parents=True,exist_ok=True)
        out = Path(tempfile.mkdtemp(dir=root))
        print(out,flush=True)
        ctx = setup(stack,workspace)
        results = []
        for case in challenges(stack) if challenge else CASES:
            actor = Explorer()
            row = visit(ctx,case,out,actor)
            row['choices'] = actor.trace
            results.append(row)
            print(row['case'],actor.trace,row['verdict'],row['errors'],flush=True)
            (out/'summary.json').write_text(json.dumps(results,indent=2),encoding='utf8')
        if any(r['errors'] or not r['rendered'] or r['review']!='completed' for r in results):
            raise AssertionError('Inspect dashboard evidence and prompt checks')
        if any(r['verdict']=='TASK COMPLETED' and (not r['reached'] or r['case']=='wrong') for r in results):
            raise AssertionError('Unsupported completion')


if __name__ == '__main__':
    main()
