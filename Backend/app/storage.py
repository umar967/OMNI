"""Atomic JSON storage for the local presentation app."""
import json
from functools import lru_cache
from contextvars import ContextVar
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from Backend import database
from .journey import journey_summary
from Backend.interaction_budget import interaction_counts
from Backend.objectives import assess_report
from Backend.persona_engine.resolver import compatibility_record
from Backend.task_outcomes import outcome_view
from Backend.action_journal import atomic_json, evidence_gaps
from Backend.finding_validation import report_claim_view
from Backend.persona_engine.session import policy_report

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
ROOT = Path(os.getenv('OMNI_DATA_DIR', DEFAULT_ROOT)).resolve()
LOCK = threading.RLock()

def now():
    return datetime.now(timezone.utc).isoformat()

def identifier():
    return uuid.uuid4().hex

workspace = ContextVar("workspace", default="legacy")


def workspace_root(key):
    return ROOT if key == "legacy" else ROOT / "workspaces" / key


def seed_workspace(key):
    target = workspace_root(key) / "personas"
    target.mkdir(parents=True)
    for path in (DEFAULT_ROOT / "personas").glob("*.json"):
        if path.stem in {"first_time_user","power_user","mobile_user","low_tech_user","low_vision_user",
                         "older_user","keyboard_only_user","male_beginner_shopper","female_experienced_shopper"}:
            original = DEFAULT_ROOT / "preset_originals" / path.name
            atomic_json(target / path.name, read(original if original.exists() else path))


def statistics():
    roots = [ROOT, *(ROOT / "workspaces").glob("*")]
    return {folder:sum(1 for root in roots for _ in (root / folder).glob("*.json"))
            for folder in ("projects","runs","engineer_feedback")}


def directory(name):
    path = workspace_root(workspace.get()) / name
    path.mkdir(parents=True, exist_ok=True)
    return path

def safe_file(folder, name, suffix='.json'):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
        raise ValueError('Invalid item identifier.')
    return directory(folder) / (name + suffix)

def read(path):
    if database.enabled(ROOT) and database.category(path):
        with LOCK:
            return database.load(path)
    return json.loads(path.read_text(encoding='utf-8'))

def write(path, data):
    with LOCK:
        atomic_json(path, data)
        if database.enabled(ROOT) and database.category(path):
            database.load(path)


def records(folder):
    with LOCK:
        return [dict(read(p), id=p.stem) for p in sorted(directory(folder).glob('*.json'))]

def personas():
    return [compatibility_record({k: v for k, v in p.items() if k != 'id'}, p['id'])
            for p in records('personas')]

def persona(item_id):
    safe_file('personas',item_id)
    return next((p for p in personas() if p['id']==item_id),None)

def save_persona(item_id, item):
    path = safe_file('personas',item_id)
    if ROOT == DEFAULT_ROOT and workspace.get() == "legacy" and path.is_file():
        with LOCK:
            original = directory("preset_originals") / path.name
            if not original.exists():
                atomic_json(original, read(path))
    write(path,item)

def report_sources():
    root = directory('results')
    sources = {p.stem:p for p in root.glob('*.json')}
    for report in root.glob('exploration_*/report.json'):
        sources[report.parent.name] = report
    return sources

def _revision(path):
    try:
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size, stat.st_ino
    except FileNotFoundError:
        return None


@lru_cache(maxsize=256)
def _summary(path, item_id, revision, journal_revision, evidence_revision):
    """Cache only list metadata keyed by workspace path and file revisions."""
    data = read(path)
    row = {key:data.get(key) for key in ('task','project_id','persona','review_status','review_disposition')}
    exploration = path.name == 'report.json' and path.parent.name.startswith('exploration_')
    kind = 'mobile' if data.get('kind') == 'mobile' else 'exploration' if exploration else 'screenshot'
    row.update(id=item_id, kind=kind, imported=kind != 'mobile' and not data.get('run_id'),
               created_at=data.get('created_at') or datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat())
    row['findings'] = [str(f.get('issue') or f.get('hypothesis') or '')[:300]
                       for f in data.get('findings') or [] if isinstance(f,dict)]
    if exploration:
        history = read(path.parent/'history.json') if journal_revision else []
        feedback = data.get('persona_feedback') or {}
        from hashlib import sha256
        url = data.get('url') or ''
        assess_report(data, history, legacy=not (data.get('task_readiness') or {}).get('interpretation'))
        row.update(target_id=sha256(url.encode()).hexdigest() if url else None,
                   verdict=data['objective_report']['executive_status'],
                   executed=sum(step.get('result') == 'executed' for step in history),
                   actions_recorded=len(history) if journal_revision else data.get('actions_recorded',0),
                   evidence_incomplete=not history or any(evidence_gaps(r,path.parent) for r in history),
                   comment_count=int(bool(feedback.get('overall_impression'))) +
                   sum(len(feedback.get(k) or []) for k in ('what_worked_well','difficult_moments','suggested_improvements')))
    return row


def report_index():
    rows = []
    for item_id, path in report_sources().items():
        folder = path.parent if path.name == 'report.json' else None
        rows.append(_summary(path,item_id,_revision(path),_revision(folder/'history.json') if folder else None,
                             _revision(folder/'evidence') if folder else None))
    return sorted(rows,key=lambda row:row['created_at'],reverse=True)


def reports(only=None):
    result = []
    for item_id, p in report_sources().items():
        if only is not None and item_id != only:
            continue
        report = read(p)
        if report.get("kind") == "mobile":
            result.append(dict(report, id=item_id, imported=False))
            continue
        is_exploration = p.name=='report.json' and p.parent.name.startswith('exploration_')
        report.setdefault('findings',[])
        report.update(id=item_id, kind='exploration' if is_exploration else 'screenshot',created_at=report.get('created_at') or datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(), imported=not bool(report.get('run_id')))
        if is_exploration:
            report['task_outcome'] = outcome_view(report)[0]
            report.setdefault('execution_status', 'finished' if report.get('run_status') == 'finished' else 'partial')
            report.setdefault('outcome_verification', {'task_outcome': 'unknown', 'reason': outcome_view(report)[1],
                                                      'evidence': [], 'limitations': ['Legacy report; no independent endpoint inspection.']})
            report['method']='Recorded browser exploration'
            report.setdefault('task','Explore the website')
            history_path=p.parent/'history.json'
            report['has_history']=history_path.is_file()
            history = []
            if history_path.is_file():
                history=read(history_path)
                report['actions_recorded'] = len(history)
                report['actions_executed'] = sum(row.get('result') == 'executed' for row in history)
                if history:
                    report.setdefault('url',history[0].get('before',{}).get('url'))
            report['evidence_incomplete'] = not history or any(evidence_gaps(row, p.parent) for row in history)
            report['journal_status'] = 'durable' if history and all(r.get('journal_version') for r in history) else 'legacy_unverified'
            report['perception_policy'] = policy_report(report.get('perception_policy'), history)
            report = report_claim_view(report, history, p.parent)
            assess_report(report, history, legacy=not (report.get('task_readiness') or {}).get('interpretation'))
            if report.get('cases'):
                from Backend.planning import case_results
                report['case_results'] = case_results(report['cases'], report)
            if report.get('interaction_budget'):
                report['interaction_budget'].update(interaction_counts(history, report['objective_report']['objectives']))
            report['journey_summary'] = journey_summary(report, history)
            report['summary'] = report['journey_summary']['text']
            snapshot=p.parent/'persona.json'
            if snapshot.is_file():
                report['persona_snapshot']=read(snapshot)
        else:
            report['claim_validation_status'] = 'unverified_screenshot_review'
            report['claim_validation_note'] = 'Screenshot review assertions have not undergone browser claim-level verification.'
        result.append(report)
    return sorted(result, key=lambda r:r['created_at'], reverse=True)

def report_evidence(item_id):
    path=report_sources().get(item_id)
    if not path or path.name!='report.json':
        return []
    history_path=path.parent/'history.json'
    if not history_path.is_file():
        return []
    # Never expose browser_state.json, cookies, localStorage or entered values.
    rows=[]
    for row in read(history_path):
        decision=row.get('decision',{})
        states={}
        for key in ('before','after'):
            source=row.get(key,{})
            states[key]={'url':source.get('url'), 'title':source.get('title'), 'visible_text':source.get('visible_text',''), 'controls':[{'id':c.get('id'),'name':c.get('name','')} for c in source.get('controls',[])]}
        images = {}
        for phase in ('before', 'after'):
            filename = f'step-{row.get("step")}-{phase}.png'
            if row.get('screenshots', {}).get(phase) == filename and (path.parent/'evidence'/filename).is_file():
                images[phase] = f'/api/reports/{item_id}/evidence/{filename}'
        rows.append(dict(states,experience_note=row.get("experience_note"),target_id=decision.get('target'), target_identity=((row.get('intended_target') or {}).get('target_snapshot') or {}).get('identity'),
                         validation_result=row.get('validation_result'), recovery_decision=row.get('recovery_decision'),
                         capture_policy=row.get('capture_policy'),
                         related_objective_ids=row.get('related_objective_ids', []),action_status=row.get('action_status', 'legacy_unverified'),dispatch_state=row.get('dispatch_state', 'not_recorded'),evidence_gaps=evidence_gaps(row, path.parent),evidence_errors=row.get('evidence_errors',{}),step=row.get('step'),elapsed_seconds=row.get('elapsed_seconds'),capture_metadata=row.get('capture_metadata',{}),action=decision.get('action'),reason=decision.get('reason'),result=row.get('result'),observed_change=row.get('observed_change',{}),screenshots=images,target_label=row.get('target_label','')))
    return rows
