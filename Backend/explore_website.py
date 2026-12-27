"""Bounded live exploration with a first-time-user persona."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import time
from urllib.parse import urlparse
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from Backend.interaction_budget import BudgetExpired, DEFAULT_PILOT_LIMIT, InteractionBudget, dispatch_count
from Backend.objectives import assess_report, final_inspection, record_navigation
from Backend.flow_coverage import assess_flows
from Backend.action_journal import ActionJournal, atomic_json
from Backend.action_safety import snapshot, execute_validated, install_navigation_guard
from Backend.app.visual_evidence import capture_step
from Backend.agents.gemini_requests import ModelRequestError, configured_key, configured_model
from Backend.persona_engine.resolver import resolve_persona, agent_persona
from Backend.persona_engine.session import PerceptionSession
from Backend.text_observations import observe_text
from Backend.task_outcomes import TaskContract, verify, unverified, attach_verification

ROOT = Path(__file__).resolve().parent
SELECTOR = ('button, a[href], input:not([type="hidden"]), textarea, select, '
            '[role="button"], [role="link"], [role="tab"], [role="checkbox"], '
            '[role="radio"], [contenteditable="true"]')


def save(path, data):
    atomic_json(path, data)
    from Backend import database
    if database.enabled(ROOT) and database.category(path):
        database.load(path)


def observe(page):
    """Return viewport controls and their handles; IDs are local to this snapshot.

    Geometry uses CSS pixels. Visibility metadata describes CSS/viewport state,
    not occlusion, clipping by ancestors, or Playwright actionability.
    """
    handles, controls = {}, []
    open_dialog = page.query_selector('dialog[open]')
    control_scope = open_dialog if open_dialog else page
    for element in control_scope.query_selector_all(SELECTOR):
        data = element.evaluate('''el => {
            const r = el.getBoundingClientRect(), s = getComputedStyle(el);
            if (!r.width || !r.height || s.visibility === 'hidden' ||
                s.display === 'none' || r.bottom <= 0 || r.top >= innerHeight ||
                r.right <= 0 || r.left >= innerWidth) return null;
            const labels = [...(el.labels || [])].map(x => x.innerText).join(' ');
            const labelled = (el.getAttribute('aria-labelledby') || '').split(' ')
                .map(id => document.getElementById(id)?.innerText || '').join(' ');
            const intersectionWidth = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0));
            const intersectionHeight = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
            let effectiveOpacity = 1;
            for (let node = el; node; node = node.parentElement) {
                effectiveOpacity *= Number(getComputedStyle(node).opacity);
            }
            return {tag: el.tagName.toLowerCase(), type: el.type || '',
                privacy_sensitive: !!el.closest('[contenteditable="true"],[data-omni-private],[data-private]'),
                name: el.getAttribute('aria-label') || labelled.trim() || labels ||
                      el.innerText?.trim() || el.getAttribute('placeholder') || '',
                disabled: el.matches(':disabled') || el.getAttribute('aria-disabled') === 'true',
                value: el.type === 'password' ? '[redacted]' : (el.value || ''),
                checked: el.checked ?? null,
                bounding_box: {x: r.x, y: r.y, width: r.width, height: r.height},
                viewport_position: {center_x: (r.left + r.width / 2) / innerWidth,
                    center_y: (r.top + r.height / 2) / innerHeight,
                    visible_fraction: intersectionWidth * intersectionHeight / (r.width * r.height)},
                style: {font_size: s.fontSize, color: s.color, background_color: s.backgroundColor},
                visibility: {css_visibility: s.visibility, display: s.display,
                    effective_opacity: effectiveOpacity, intersects_viewport: true,
                    fully_in_viewport: r.left >= 0 && r.top >= 0 &&
                        r.right <= innerWidth && r.bottom <= innerHeight},
                label_metadata: {dom_id: el.id || '', role: el.getAttribute('role') || '',
                    aria_label: el.getAttribute('aria-label') || '',
                    aria_labelledby: el.getAttribute('aria-labelledby') || '',
                    labelledby_text: labelled.trim(), associated_labels: labels,
                    placeholder: el.getAttribute('placeholder') || '',
                    title: el.getAttribute('title') || ''},
                options: el.tagName === 'SELECT' ? [...el.options].map(o =>
                    ({text: o.text, value: o.value})) : []};
        }''')
        if data is None:
            element.dispose()
            continue
        index = len(controls)
        data['target_snapshot'] = snapshot(element)
        # Use the same semantic sample for the decision and later revalidation.
        for key in ('tag', 'type', 'name'):
            data[key] = data['target_snapshot']['semantic'][key]
        data['disabled'] = not data['target_snapshot']['enabled']
        data['id'] = index
        controls.append(data)
        handles[index] = element
    text = page.evaluate('''() => {
       const visible_scope = document.querySelector('dialog[open]') || document.body;
       const walker = document.createTreeWalker(visible_scope, NodeFilter.SHOW_TEXT);
        const chunks = []; let node;
        while (node = walker.nextNode()) {
            if (!node.textContent.trim() || ['SCRIPT','STYLE','NOSCRIPT'].includes(node.parentElement.tagName)) continue;
            const range = document.createRange(); range.selectNodeContents(node);
            const r = range.getBoundingClientRect(), s = getComputedStyle(node.parentElement);
            if (r.width && r.height && r.bottom > 0 && r.top < innerHeight &&
                r.right > 0 && r.left < innerWidth && s.visibility !== 'hidden' &&
                s.display !== 'none') chunks.push(node.textContent.trim());
        }
        return chunks.join('\\n');
    }''')
    text_observation = observe_text(page, handles, SELECTOR)
    return {'url': page.url, 'title': page.title(), 'visible_text': text, 'controls': controls,
            'text_observation':text_observation,
            'viewport': page.evaluate('() => ({width: innerWidth, height: innerHeight})'),
            'scroll': page.evaluate('() => ({x: scrollX, y: scrollY, height: document.documentElement.scrollHeight})')}, handles


def release(handles):
    for handle in handles.values():
        try:
            handle.dispose()
        except Exception:
            pass  # Navigation may already have destroyed the document.


def execute(page, decision, observation, handles, home, on_dispatch=lambda: None):
    return execute_validated(page, decision, observation, handles, home, on_dispatch)


def coverage(history, catalog):
    observed, attempted = set(), set()
    for row in history:
        for state in (row['before'], row.get('after', {})):
            if not state:
                continue
            observed.update((state['url'], c['tag'], c['name']) for c in state['controls'])
        for c in row['before']['controls']:
            if c['id'] == row['decision'].get('target'):
                attempted.add((row['before']['url'], c['tag'], c['name']))
    return {'pages_observed': sorted({s['url'] for r in history for s in (r['before'], r.get('after', {})) if s.get('url')}),
            'areas_attempted': sorted({r['decision'].get('area', 'Unknown') for r in history}),
            'flows': assess_flows(history, catalog),
            'observed_controls_not_targeted': [list(c) for c in sorted(observed - attempted)],
            'note': 'Configured flows show observed states after matching actions; this is not proof of whole-site coverage or human usability.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--technical-analysis', action='store_true', help='Request a separate Gemini analysis after persona feedback')
    parser.add_argument('--url', default='http://127.0.0.1:5173/')
    parser.add_argument('--max-actions', type=int, default=DEFAULT_PILOT_LIMIT)
    parser.add_argument('--provider', choices=['gemini'], default='gemini')
    parser.add_argument('--model', help='Gemini model ID')
    parser.add_argument('--persona', type=Path, help='Built-in or custom persona JSON; defaults to first_time_user.json')
    parser.add_argument('--task-contract', type=Path, help='Developer-authored task endpoint JSON; never generated by the decision model')
    parser.add_argument('--flows', type=Path, default=ROOT / 'flow_catalog.json',
                        help='JSON catalog of site flows to track; does not direct the persona')
    parser.add_argument(
    '--resume',
    type=Path,
    help='Continue an existing exploration folder from its saved history',)
    args = parser.parse_args()
    if args.max_actions < 1 or urlparse(args.url).scheme not in {'http', 'https'}:
        parser.error('Use an HTTP(S) URL and a positive action limit')
    load_dotenv(ROOT / '.env')
    if not configured_key():
        parser.error('Supply your Gemini API key through GEMINI_API_KEY before starting Chrome.')
    if args.model:
        os.environ['GEMINI_MODEL'] = args.model
    model = configured_model()
    from Backend.agents.exploration_agent import apply_review, clean_review, explore_next, review_run
    if args.resume:
        if args.persona:
            parser.error('--persona cannot replace the saved persona during resume')
        run_dir = args.resume.resolve()
        results_dir = (ROOT / 'results').resolve()

        if run_dir.parent != results_dir or not run_dir.name.startswith('exploration_'):
            parser.error('--resume must point to an exploration folder inside results')

        required = ['persona.json', 'flow_catalog.json', 'history.json',
                    'report.json', 'browser_state.json']
        missing = [name for name in required if not (run_dir / name).is_file()]
        if missing:
            parser.error('Cannot resume: missing ' + ', '.join(missing))

        persona = json.loads((run_dir / 'persona.json').read_text(encoding='utf-8'))
        # New snapshots retain the canonical configuration; old snapshots still migrate.
        if 'runtime_profile' in persona:
            persona = persona['runtime_profile']['persona']
        runtime = resolve_persona(persona).require_supported()
        perception = PerceptionSession(runtime)
        persona = agent_persona(runtime)
        catalog = json.loads((run_dir / 'flow_catalog.json').read_text(encoding='utf-8'))
        history = json.loads((run_dir / 'history.json').read_text(encoding='utf-8'))
        previous_report = json.loads((run_dir / 'report.json').read_text(encoding='utf-8'))
        events = previous_report.get('events', [])

        if any(r.get('action_status') == 'outcome_unknown' or
               (not r.get('journal_version') and r.get('result') == 'automation_error') for r in history):
            parser.error('Cannot automatically resume after uncertain dispatch; inspect the saved evidence first.')

        if not history:
            parser.error('Cannot resume a run with no recorded actions')

        args.url = history[0]['before']['url']
    else:
        persona = json.loads(
            (args.persona or ROOT / 'personas/first_time_user.json').read_text(encoding='utf-8')
        )
        catalog = json.loads(args.flows.read_text(encoding='utf-8'))
        run_dir = ROOT / 'results' / (
            'exploration_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        )
        run_dir.mkdir(parents=True)
        runtime = resolve_persona(persona).require_supported()
        perception = PerceptionSession(runtime)
        persona = agent_persona(runtime)
        save(run_dir / 'persona.json', dict(persona, runtime_profile=runtime.model_dump()))
        save(run_dir / 'flow_catalog.json', catalog)
        history, events = [], []
        save(run_dir / 'report.json', {
            'persona': persona['name'], 'run_status': 'running',
            'review_status': 'unavailable', 'actions_recorded': 0,
            'findings': [],
            'persona_feedback': None,
            'feedback_type': 'simulated_persona_experience',
            'note': 'Persona experience review has not run yet.',
        })
    contract_data = (json.loads(args.task_contract.read_text(encoding='utf-8')) if args.task_contract else
                     previous_report.get('task_contract') if args.resume else None)
    contract = TaskContract.model_validate(contract_data or {'description': persona.get('task') or persona.get('goal', 'Explore the website')})
    from Backend.task_engine import UniversalTask, resolve_task
    definition = UniversalTask(method='live', contract=contract)
    readiness = resolve_task(definition, runtime.persona, args.url)
    readiness.require_supported()
    persona['task'] = contract.description
    verification = unverified('No endpoint inspection has run yet.')
    execution_status = 'partial'
    initial_report = json.loads((run_dir / 'report.json').read_text(encoding='utf-8'))
    initial_report.update(task_readiness=readiness.model_dump(), execution_status='partial', task=contract.description, review_status='unavailable',
                          perception_policy=perception.report(history))
    attach_verification(initial_report, contract, verification)
    save(run_dir / 'report.json', initial_report)
    budget = InteractionBudget(contract.description, args.max_actions, history, initial_report.get('interaction_budget'))
    budget.ledger(initial_report, history)
    stop_reason = 'Exploration ended.'
    model_failed = False
    journal = ActionJournal(run_dir / 'history.json', history)
    journal.flush()
    started = journal.started
    print(f"Persona: {persona['name']} | Provider: {args.provider} | Limit: {args.max_actions} actions\nResults: {run_dir}", flush=True)
    print('Each decision calls the chosen model. Ctrl+C stops exploration and saves progress.', flush=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, timeout=15000)
        context_options = {'viewport': {'width': 1366, 'height': 768}}
        if args.resume:
            context_options['storage_state'] = str(run_dir / 'browser_state.json')
            print(f'Resuming after step {history[-1]["step"]} from the last recorded page.',
                  flush=True)
            events.append({
                'type': 'resume',
                'message': 'Restored cookies and local storage, then reopened the last URL. '
                           'Temporary page state such as open dialogs was not restored.',
            })
        context = browser.new_context(**context_options)
        context.set_default_timeout(6000)
        context.set_default_navigation_timeout(15000)
        install_navigation_guard(context, args.url)
        page = context.new_page()
        def close_popup(popup):
            events.append({'type': 'limitation', 'message': 'New tab closed; popup flow untested'})
            popup.close()
        context.on('page', close_popup)
        def dismiss_dialog(dialog):
            events.append({'type': 'dialog', 'message': dialog.message})
            dialog.dismiss()
        page.on('dialog', dismiss_dialog)
        try:
            resume_url = (history[-1].get('after') or history[-1]['before'])['url'] if args.resume else args.url
            if args.resume:
                page.goto(resume_url, wait_until='domcontentloaded')
            else:
                record_navigation(page, resume_url, initial_report)
            page.wait_for_timeout(1000)
            for step in budget.steps(history, print):
                if getattr(contract.endpoint, 'strategy', None) == 'video_playback':
                    inspection = verify(page, contract, step=step)
                    boundary = budget.boundary(inspection)
                    if boundary:
                        stop_reason = boundary
                        break
                before, handles = observe(page)
                try:
                    perceived = perception.perceive(before)
                    print(f'\n[Step {step}; dispatched {dispatch_count(history)}/{args.max_actions}] Asking persona...', flush=True)
                    decision_context = budget.decision_context(persona, history)
                    budget.check_time()
                    decision = perception.decide(explore_next, decision_context, perceived, history)
                    print(f"{decision.get('action')} target={decision.get('target')} | {decision.get('reason')}", flush=True)
                    row = journal.begin(step, before, decision, round(time.monotonic() - started, 2))
                    perception.record_before(journal, row, perceived)
                    target = handles.get(decision.get('target')) if type(decision.get('target')) is int and decision['target'] in perceived.allowed_targets else None
                    journal.capture(row, page, run_dir, 'before', capture_step, target)
                    budget.check_time()
                    if getattr(contract.endpoint, 'strategy', None) in ('cart_items','cart_product') and page.url == contract.endpoint.expected_url:
                        journal.update(row, cart_before=verify(page, contract, step=step).model_dump())
                    budget.check_time()
                    result = perception.execute(journal, row, perceived, execute, page, handles, args.url)
                    journal.observe_after(row, page, observe, release, settle_ms=1000)
                    perception.record_after(journal, row)
                    journal.capture(row, page, run_dir, 'after', capture_step)
                    verification = verify(page, contract, step=step)
                    if getattr(contract.endpoint, 'strategy', None) in ('cart_items','cart_product'):
                        journal.update(row, cart_after=verification.model_dump())
                    elif contract.endpoint and verification.evidence:
                        journal.update(row, endpoint_inspection=verification.model_dump())
                    save(run_dir / 'history.json', history)
                    context.storage_state(path=str(run_dir / 'browser_state.json'))
                    progress_report = {'url':args.url, 'task_readiness':readiness.model_dump(),
                        'persona': persona['name'], 'run_status': 'running',
                        'execution_status': 'partial', 'task': contract.description,
                        'review_status': 'unavailable', 'actions_recorded': len(history),
                        'last_step': step, 'coverage': coverage(history, catalog),
                        'findings': [], 'persona_feedback': None,
                        'feedback_type': 'simulated_persona_experience',
                        'note': 'Provisional progress only; persona experience review has not run.'}
                    progress_report['perception_policy'] = perception.report(history)
                    attach_verification(progress_report, contract, verification)
                    budget.observe(row)
                    budget.ledger(progress_report, history)
                    journal.update(row, related_objective_ids=[o['id'] for o in budget.objectives if step in o['steps']])
                    progress_report['interaction_budget'] = budget.snapshot(history, 'running')
                    save(run_dir / 'report.json', progress_report)
                    print(f"Result: {result}; changes: {row['observed_change']}", flush=True)
                    if result == 'outcome_unknown':
                        stop_reason = 'Uncertain action dispatch; automatic retries disabled.'
                        break
                    boundary = budget.boundary(verification)
                    if boundary:
                        stop_reason = boundary
                        break
                    if row.get('perception_rejection') or result == 'perception_scanned' or result.startswith('refresh_required:'):
                        continue  # Observe anew; never rebind the old ID.
                    if row.get('duplicate_block') and not any(r.get('duplicate_block') for r in history[:-1]) and verification.task_outcome != 'verified_complete':
                        continue  # One fresh decision after a known, undispatched duplicate.
                    if result.startswith('blocked:') or result == 'automation_error':
                        stop_reason = 'Execution boundary: ' + result
                        break
                    if not budget.remaining:
                        execution_status = 'finished'
                        stop_reason = 'All required objectives independently verified.'
                        break
                    if decision.get('action') == 'stop':
                        execution_status = 'finished'
                        stop_reason = 'Persona stopped: ' + decision.get('reason', '')
                        break
                    if len(history) >= 4 and all(not any(r['observed_change'].values()) for r in history[-4:]):
                        stop_reason = 'Four attempts without measured change; stopped to avoid a loop.'
                        break
                finally:
                    release(handles)
            stop_reason = budget.reason or stop_reason
            final_inspection(initial_report, contract, page, observe, release)
            verification = verify(page, contract, step=len(history) or None, final=True)
        except BudgetExpired as exc:
            stop_reason = str(exc)
        except KeyboardInterrupt:
            execution_status = 'cancelled'
            verification = unverified('Session cancelled before final endpoint inspection.')
            stop_reason = 'Stopped by user; partial run.'
        except Exception as exc:
            execution_status = 'partial' if history else 'failed'
            verification = unverified('Execution failure prevented final endpoint inspection.')
            model_failed = isinstance(exc, ModelRequestError)
            if model_failed:
                failure_disposition = getattr(exc, 'review_disposition', 'provider_failure')
            stop_reason = f'Execution/model error: {exc}'
        finally:
            try:
                context.close()
            except Exception:
                pass
            try:
                browser.close()
            except Exception:
                pass
    report = {'persona': persona['name'], 'provider': 'gemini', 'model': model, 'stop_reason': stop_reason,
              'run_status': 'failed' if execution_status in ('failed', 'cancelled') or model_failed else 'finished',
              'task_readiness': readiness.model_dump(),
              'execution_status': execution_status, 'task': contract.description, 'url': args.url,
              'actions_recorded': len(history), 'coverage': coverage(history, catalog),
              'events': events, 'findings': [], 'persona_feedback': None,
              'feedback_type': 'simulated_persona_experience',
              'review_status': 'unavailable', 'limitations': [
                  'Simulated persona reactions are AI inferences, not measured human feelings.',
                  'Feedback and candidate findings require review against the recorded evidence.',
                  'Viewport DOM only: no visual analysis, human behavior measurement, iframe or shadow-DOM traversal.',
                  'Account submissions, payments, external pages and popup flows are untested.',
                  'One-second observations can miss delayed responses; no-change is not proof of a defect.']}
    if 'final_cart_observation' in initial_report:
        report['final_cart_observation'] = initial_report['final_cart_observation']
    if 'initial_navigation' in initial_report:
        report['initial_navigation'] = initial_report['initial_navigation']
    if model_failed:
        report['review_disposition'] = failure_disposition
    report['perception_policy'] = perception.report(history)
    attach_verification(report, contract, verification)
    assess_report(report, history)
    save(run_dir / 'history.json', history)
    save(run_dir / 'report.json', report)
    if history and not model_failed:
        print('\nReviewing the persona experience from saved interactions...', flush=True)
        try:
            review = clean_review(review_run(persona, perception.history(history), None, technical_analysis=args.technical_analysis), history, report['outcome_verification'], run_dir)
            apply_review(report, review)
        except (Exception, KeyboardInterrupt) as exc:
            report['review_disposition'] = getattr(exc, 'review_disposition', 'provider_failure' if isinstance(exc, ModelRequestError) else 'processing_failure')
            report['review_error'] = str(exc) or 'Review interrupted'
            report['limitations'].append('Review failed; empty findings does not mean no issues.')
    budget.ledger(report, history)
    report['interaction_budget'] = budget.snapshot(history, report['execution_status'])
    assess_report(report, history)
    save(run_dir / 'report.json', report)
    print(f"\n{stop_reason}\nRecorded {len(history)} steps; "
          f"persona experience review: {report['review_status']}; "
          f"{len(report['findings'])} candidate issues.")
    print(f"Read: {run_dir / 'report.json'}\nEvidence: {run_dir / 'history.json'}")


if __name__ == '__main__':
    main()
