"""Render only the synthetic M9 evidence pack. No network, remote assets or scripts."""
from html import escape
import json
from pathlib import Path

from Backend.research.benchmark_m9 import CASES, ROOT


def render(folder):
    summary = json.loads((folder/'summary.json').read_text(encoding='utf8'))
    if [r['case'] for r in summary] != [case[0] for case in CASES]:
        raise ValueError('Expected all M9 cases')
    sections = []
    baseline = json.loads((ROOT/'benchmark_m9.json').read_text(encoding='utf8'))
    if summary != baseline:
        entries = []
        for old, new in zip(baseline, summary, strict=True):
            if old['case'] != new['case']:
                raise ValueError('Mismatched case')
            entries.append(f'<tr><td><a href="#{escape(new["case"])}">{escape(new["case"])}</a></td>'
                           f'<td>{escape(old["verdict"])}</td><td>{escape(new["verdict"])}</td></tr>')
        sections.append('<h2>Verification comparison</h2><table><tr><th>Journey</th>'
                        '<th>Milestone 9</th><th>Current run</th></tr>'+''.join(entries)+'</table>')
    for case, result in zip(CASES, summary):
        code, _, _, brief, _, labels, _, _ = case
        report = json.loads((folder/code/'report.json').read_text(encoding='utf8'))
        history = json.loads((folder/code/'history.json').read_text(encoding='utf8'))
        script = [r for r in history if r['result']=='executed']
        if len(script) != len(labels) or result['errors']:
            raise ValueError(code)
        steps = []
        for row in script:
            pictures = []
            for phase in ('before','after'):
                image = folder/code/'evidence'/row['screenshots'][phase]
                if not image.is_file() or image.parent.resolve() != (folder/code/'evidence').resolve():
                    raise ValueError('Invalid image path')
                src = escape(image.relative_to(folder).as_posix())
                pictures.append(f'<a href="{src}"><img src="{src}" alt="{phase} step {row["step"]}">{phase.title()}</a>')
            steps.append(f'<h3>{row["step"]}. {escape(row["target_label"])}</h3><div>{"".join(pictures)}</div>')
        objectives = ''.join(f'<li><b>{escape(o["status"])}</b> · {escape(o["expected"])}<br>{escape(o["actual"])}</li>'
                             for o in report['objective_report']['objectives'])
        sections.append(f"""<article id="{code}">
        <small>{escape(report['persona'])} · {escape(result['selected'] or 'Developer instruction')}</small>
        <h2>{escape(report['task'])}</h2><p>Original brief · {escape(brief)}</p>
        <strong>{escape(result['verdict'])}</strong> · Endpoint: {escape(result['endpoint'])}
        <blockquote>Simulated feedback · {escape(result['feedback'])}</blockquote>
        <p>Recorded excerpt · {escape(result['quote'])}</p>
        <details><summary>Objective checks</summary><ol>{objectives}</ol></details>
        {''.join(steps)}<p><a href="{code}.png">Dashboard capture</a> ·
        <a href="{code}/report.json">Report JSON</a> · <a href="{code}/history.json">Action journal</a></p></article>""")
    html = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
    <title>OMNI · Browser evidence</title><style>
    body{background:#f1f5ed;color:#18382d;font:17px/1.55 system-ui;margin:4% auto;max-width:1120px;padding:0 3%}
    table{width:100%;text-align:left;font-size:0.9em}td,th{padding:6px;border-bottom:1px solid #ccd9cd}
    article{background:white;border:1px solid #d6e2d5;border-radius:16px;margin:28px 0;padding:3%}
    a,summary{color:#1b624c;cursor:pointer}img{width:100%;display:block;border:1px solid #d6e2d5}
    div{display:grid;grid-template-columns:1fr 1fr;gap:2%}li{margin:1em 0}
    blockquote{margin:16px 0;padding:12px;background:#edf5ec}h2{line-height:1.2}
    @media(max-width:640px){div{display:block}}</style>
    <h1>OMNI · Local browser journeys</h1>
    <p>Real Chrome actions on synthetic sites. Scripted decisions and comments.
    No live model or human participant. Endpoint state and whole-task verdict are separate.</p>"""
    (folder/'index.html').write_text(html+''.join(sections),encoding='utf8')


if __name__ == '__main__':
    import sys
    root = ROOT/'generated'/'m9'
    path = (root/sys.argv[1]).resolve()
    if path.parent != root.resolve():
        raise ValueError('Expected a local benchmark folder name')
    render(path)
