"""Compare locally saved verification runs and link the actual browser captures."""
from html import escape
import json
from pathlib import Path
import sys

from Backend.research.benchmark_m11 import CASES, ADDITIONAL, ROOT


def read(folder, cases):
    data = json.loads((folder/'summary.json').read_text(encoding='utf8'))
    rows = data['results']
    for row, case in zip(rows,cases,strict=True):
        if (row['case'],row['expected']) != (case[0],case[-1]):
            raise ValueError('Case drift')
        path = folder/row['case']
        journal, = json.loads((path/'history.json').read_text(encoding='utf8'))
        report = json.loads((path/'report.json').read_text(encoding='utf8'))
        if (journal['dispatch_state']!='acknowledged' or journal['target_label']!=case[3]
                or report['objective_report']['executive_status']!=row['verdict']):
            raise ValueError(row['case'])
        if not all((path/'evidence'/f'step-1-{phase}.png').is_file() for phase in ('before','after')):
            raise ValueError('Missing screenshot')
    return data


def totals(data):
    rows = data['results']
    return dict(positives=sum(r['expected'] for r in rows),
                verified=sum(r['expected'] and r['match'] for r in rows),
                negatives=sum(not r['expected'] for r in rows),
                false_completions=sum(not r['expected'] and not r['match'] for r in rows))


def compare(previous, current, additional):
    folders = [previous,current,additional]
    parts = [read(previous,CASES),read(current,CASES),read(additional,ADDITIONAL)]
    if parts[0]['lab']!=parts[1]['lab']:
        raise ValueError('TestLab index drift')
    output = dict(zip(('baseline','updated','additional'),parts))
    html = """<!doctype html><meta charset=utf-8><title>OMNI verification comparison</title>
    <style>body{font:17px/1.6 system-ui;margin:4% auto;max-width:1080px;color:#18382d;background:#f5f8f2}
    article{background:white;padding:20px;margin:14px 0;border-radius:16px}a{color:#175747}img{width:48%}
    .miss{border-left:6px solid #aa5217}small{color:#555}</style>
    <h1>OMNI · Verification comparison</h1>
    <p>Real local Chrome clicks with scripted targets. No model or external site.
    Expected negative means completion should be withheld, including insufficient evidence.</p>"""
    for (key,part),folder in zip(output.items(),folders):
        part['counts']=totals(part)
        print(key,part['counts'])
        html+=f'<h2>{key.title()}</h2>'
        for r in part['results']:
            code = r['case']
            prefix = f'../{folder.name}/{code}'
            report = json.loads((folder/code/'report.json').read_text(encoding='utf8'))
            reason = report.get('outcome_verification',{}).get('reason') or report['objective_report']['explanation']
            style = '' if r['match'] else 'miss'
            html+=f"""<article id="{key}-{code}" class="{style}">
            <small>{code} · Expected {("positive" if r["expected"] else "negative")}</small>
            <h3>{escape(report["task"])}</h3><b>{escape(r["verdict"])}</b><p>{escape(reason)}</p>"""
            for phase in ('before','after'):
                url = f'{prefix}/evidence/step-1-{phase}.png'
                html+=f'<a href="{url}"><img loading="lazy" alt="{phase}" src="{url}"></a> '
            html+=f'<p><a href="{prefix}/report.json">Verification report</a> · <a href="{prefix}/history.json">Journal</a></p></article>'
    (current/'index.html').write_text(html,encoding='utf8')
    (current/'comparison.json').write_text(json.dumps(output,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    root = ROOT/'generated'/'m11'
    folders = [(root/name).resolve() for name in sys.argv[1:]]
    if len(folders)!=3 or any(p.parent!=root.resolve() for p in folders):
        raise ValueError('Supply the three benchmark folder names')
    compare(*folders)
