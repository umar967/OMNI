"""Run the selected persona against a real page and retain its interaction journal."""
import time
from Backend.planning import case_results
from Backend.generated_verification import sample
import os
from Backend.interaction_budget import BudgetExpired, InteractionBudget
from Backend.objectives import assess_report, final_inspection, record_navigation
from Backend.action_journal import ActionJournal
from Backend.action_safety import install_navigation_guard
from Backend.capabilities import browser_options
from Backend import public_browser

from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout
from Backend.explore_website import observe, execute, release
from Backend.agents.exploration_agent import explore_next, review_run, clean_review, apply_review
from Backend.agents.gemini_requests import GeminiTemporaryError, ModelRequestError, configured_model
from . import storage as db
from .visual_evidence import capture_step
from Backend.persona_engine.resolver import resolve_persona, agent_persona
from Backend.persona_engine.session import PerceptionSession
from Backend.task_outcomes import verify, unverified, attach_verification


# One masked frame per active workspace/run. Never write preview bytes to the journal.
previews = {}


def preview(page, item_id, saved=None):
    import base64
    try:
        if saved is None:
            frame = page.screenshot(type='jpeg', quality=60, timeout=1500,
                                    mask=[page.locator('input[type="password"], input[type="file"]')])
        else:
            from PIL import Image
            from io import BytesIO
            stream = BytesIO()
            with Image.open(saved) as image:
                image.convert('RGB').save(stream, format='JPEG', quality=60)
            frame = stream.getvalue()
        previews[db.workspace.get(), item_id] = base64.b64encode(frame).decode('ascii')
    except Exception:
        previews.pop((db.workspace.get(), item_id), None)


class SessionStopped(Exception):
    pass


def run_live(item_id, plan, progress):
    from Backend.task_engine import normalize_task, resolve_task
    definition = normalize_task(dict(plan, method='live'))
    readiness = resolve_task(definition, plan['persona'], plan['url'])
    readiness.require_supported()
    contract = definition.contract
    folder = db.directory('results') / ('exploration_' + item_id)
    folder.mkdir(parents=True, exist_ok=True)
    runtime = resolve_persona(plan['persona'], plan['instructions']).require_supported()
    perception = PerceptionSession(runtime)
    persona = agent_persona(runtime)
    db.write(folder / 'persona.json', dict(persona, runtime_profile=runtime.model_dump()))
    history = []
    journal = ActionJournal(folder / 'history.json', history)
    journal.flush()
    report = dict(persona=persona['name'], run_id=item_id, created_at=db.now(),
                  task=plan['instructions'], url=plan['url'], project_id=plan['project_id'],
                  persona_id=plan['persona_id'], findings=[], persona_feedback=None,
                  provider='gemini', model=configured_model(),
                  feedback_type='simulated_persona_experience', review_status='unavailable',
                  execution_status='partial',
                  run_status='running', actions_recorded=0,
                  limitations=['Persona reactions are simulated from recorded interactions.',
                               'Account submissions, payments, external navigation and popup flows are not tested.',
                               'DOM observations do not assess visual layout or contrast.'])
    report['cases'] = [c for c in plan['cases'] if c['selected']]
    report['task_readiness'] = readiness.model_dump()
    if plan.get('library_source'):
        report['library_source'] = plan['library_source']
    spec = plan.get('generated_verification')
    if spec:
        report['generated_verification'] = spec
    report['perception_policy'] = perception.report(history)
    attach_verification(report, contract, unverified('No endpoint inspection has run yet.'))
    db.write(folder / 'report.json', report)
    started = journal.started
    budget = InteractionBudget(contract.description, plan['max_actions'], history)
    budget.ledger(report, history)
    stop_reason = 'Exploration ended.'
    retryable = False
    model_failed = False
    def check_stop():
        run_path = db.safe_file('runs',item_id)
        if run_path.exists() and db.read(run_path).get('stop_requested'):
            raise SessionStopped()

    try:
        check_stop()
        reader = public_browser.Reader(plan['url'], budget.seconds) if public_browser.enabled() else None
        with sync_playwright() as p:
            browser = p.chromium.launch(**browser_options(headless=False))
            try:
                context = browser.new_context(service_workers='block', accept_downloads=False, viewport={'width':1366, 'height':768})
                context.set_default_timeout(6000)
                context.set_default_navigation_timeout(30000)
                install_navigation_guard(context, plan['url'])
                if reader or os.getenv('OMNI_PILOT_ORIGIN'):
                    from Backend.action_safety import same_origin
                    def pilot_route(route):
                        if route.request.method not in ('GET','HEAD') or (not reader and not same_origin(route.request.url, plan['url'])):
                            return route.abort()
                        if reader:
                            try:
                                reply = reader.request(route.request)
                            except Exception:
                                return route.abort()
                            return route.fulfill(**reply)
                        if os.getenv('OMNI_CONTAINER_PILOT') == '1':
                            # Require a direct URL. Redirect hops can escape routing callbacks.
                            response = route.fetch(max_redirects=0,timeout=10000)
                            try:
                                if 300 <= response.status < 400:
                                    return route.abort()
                                return route.fulfill(response=response)
                            finally:
                                response.dispose()
                        return route.fallback()
                    context.route('**/*', pilot_route)
                    context.route_web_socket('**/*', lambda ws: ws.close())

                page = context.new_page()
                context.on('page', lambda popup: popup.close())
                page.on('dialog', lambda dialog: dialog.dismiss())
                record_navigation(page, plan['url'], report)
                page.wait_for_timeout(1000)
                for step in budget.steps(history, lambda msg: progress(item_id, msg, stage='exploring')):
                    check_stop()
                    video = getattr(contract.endpoint, 'strategy', None) == 'video_playback'
                    if video:
                        inspection = verify(page, contract, step=step)
                        boundary = budget.boundary(inspection)
                        if boundary:
                            stop_reason = boundary
                            progress(item_id, stop_reason, stage='exploring')
                            break
                    before, handles = observe(page)
                    try:
                        if reader and not history:
                            preview(page, item_id)
                        perceived = perception.perceive(before)
                        progress(item_id, f'Step {step}: persona is deciding what to do.', stage='exploring')
                        decision_context = budget.decision_context(persona, history)
                        budget.check_time()
                        decision = perception.decide(explore_next, decision_context, perceived, history)
                        check_stop()
                        row = journal.begin(step, before, decision, round(time.monotonic()-started, 2), after_only=True)
                        perception.record_before(journal, row, perceived)
                        target = handles.get(decision.get('target')) if type(decision.get('target')) is int and decision['target'] in perceived.allowed_targets else None
                        if spec and spec['mode']=='automatic' and decision.get('action')=='click':
                            journal.update(row, contract_before=sample(page,spec,row['model_before'],target))
                        check_stop()
                        budget.check_time()
                        if getattr(contract.endpoint, 'strategy', None) in ('cart_items','cart_product') and page.url == contract.endpoint.expected_url:
                            journal.update(row, cart_before=verify(page, contract, step=step).model_dump())
                        budget.check_time()
                        result = perception.execute(journal, row, perceived, execute, page, handles, plan['url'])
                        if result == 'executed' and decision.get('action') == 'press' and decision.get('value') == 'Enter':
                            # Search can replace results in place or navigate. Reobserve even on timeout.
                            try:
                                page.wait_for_function("url => location.href !== url", arg=before['url'], timeout=3000)
                            except BrowserTimeout:
                                pass
                        try:
                            journal.observe_after(row, page, observe, release, settle_ms=1000)
                        finally:
                            journal.capture(row, page, folder, 'after', capture_step)
                        if reader:
                            saved = row['screenshots'].get('after')
                            preview(page, item_id, folder / 'evidence' / saved if saved else None)
                        perception.record_after(journal, row)
                        if 'contract_before' in row:
                            journal.update(row, contract_after=sample(page,spec,row.get('model_after')))
                        verification = verify(page, contract, step=step)
                        if getattr(contract.endpoint, 'strategy', None) in ('cart_items','cart_product'):
                            journal.update(row, cart_after=verification.model_dump())
                        elif contract.endpoint and verification.evidence:
                            journal.update(row, endpoint_inspection=verification.model_dump())
                        attach_verification(report, contract, verification)
                        budget.observe(row)
                        budget.ledger(report, history)
                        if spec and spec['mode']=='automatic':
                            assess_report(report,history)
                        journal.update(row, related_objective_ids=[o['id'] for o in budget.objectives if step in o['steps']])
                        report['interaction_budget'] = budget.snapshot(history, 'running')
                        report['actions_recorded'] = len(history)
                        report['perception_policy'] = perception.report(history)
                        db.write(folder / 'report.json', report)
                        progress(item_id, f'Step {step}: {decision.get("action")} — {result}.', stage='exploring')
                        if video:
                            journal.update(row, playback_inspection=verification.model_dump())
                            progress(item_id, verification.reason, stage='exploring')
                            boundary = budget.boundary(verification)
                            if boundary:
                                stop_reason = boundary
                                break
                        check_stop()
                        if result == 'outcome_unknown':
                            stop_reason = 'Uncertain action dispatch; automatic retries disabled.'
                            break
                        if row.get('perception_rejection') or result == 'perception_scanned' or result.startswith('refresh_required:'):
                            continue  # A new observation gets new IDs and handles.
                        if not budget.remaining:
                            report['execution_status'] = 'finished'
                            stop_reason = 'All required objectives independently verified.'
                            break
                        if decision.get('action') == 'stop':
                            report['execution_status'] = 'partial' if video else 'finished'
                            stop_reason = 'Persona stopped: ' + decision.get('reason', '')
                            break
                        if row.get('duplicate_block') and not any(r.get('duplicate_block') for r in history[:-1]):
                            progress(item_id, 'Duplicate withheld before dispatch. Requesting one alternative from a fresh observation.', stage='exploring')
                            continue  # One fresh decision after a known, undispatched duplicate.
                        if result.startswith('blocked:') or result == 'automation_error':
                            stop_reason = 'Reached an exploration boundary: ' + result
                            report['limitations'].append(stop_reason)
                            break
                        if len(history) >= 2 and all(
                            r['decision'].get('action') == decision.get('action') and
                            r['decision'].get('target') == decision.get('target') and
                            not any(r['observed_change'].values()) for r in history[-2:]
                        ):
                            stop_reason = 'Repeated action without observed progress; moving to feedback.'
                            break
                        if len(history) >= 4 and all(not any(r['observed_change'].values()) for r in history[-4:]):
                            stop_reason = 'Stopped after four attempts without measured change.'
                            break
                    finally:
                        release(handles)
                stop_reason = budget.reason or stop_reason
                final_inspection(report, contract, page, observe, release)
                attach_verification(report, contract, verify(page, contract, step=len(history) or None, final=True))
                assess_report(report, history)
                if report['task_outcome'] != 'verified_complete':
                    seconds = os.getenv('OMNI_FINAL_INSPECTION_SECONDS', '0')
                    hold = min(120, int(seconds)) if seconds.isascii() and seconds.isdigit() and len(seconds) <= 3 else 0
                    if hold:
                        db.write(folder / 'report.json', report)
                        progress(item_id, f'Execution stopped. Final state available for inspection for {hold}s.', stage='exploring')
                        for _ in range(hold):
                            check_stop()
                            if page.is_closed():
                                break
                            page.wait_for_timeout(1000)
            finally:
                browser.close()
    except BudgetExpired as exc:
        stop_reason = str(exc)
        report['run_status'] = 'finished'
    except (KeyboardInterrupt, SessionStopped):
        stop_reason = 'Session cancelled; partial evidence retained.'
        report['execution_status'] = 'cancelled'
        report['run_status'] = 'failed'
        attach_verification(report, contract, unverified('Session cancelled before final endpoint inspection.'))
    except ModelRequestError as exc:
        retryable = isinstance(exc, GeminiTemporaryError)
        stop_reason = str(exc)
        report['review_disposition'] = getattr(exc, 'review_disposition', 'provider_failure')
        model_failed = True
        report['run_status'] = 'failed'
        report['execution_status'] = 'partial' if history else 'failed'
        attach_verification(report, contract, unverified('Model failure prevented final endpoint inspection.'))
    except Exception:
        stop_reason = 'Browser or model execution failed; recorded actions remain available.'
        report['run_status'] = 'failed'
        report['execution_status'] = 'partial' if history else 'failed'
        attach_verification(report, contract, unverified('Execution failure prevented final endpoint inspection.'))
    else:
        report['run_status'] = 'finished'
    report['stop_reason'] = stop_reason
    report['actions_recorded'] = len(history)
    journal.flush()
    report['perception_policy'] = perception.report(history)
    if history and not model_failed and report['execution_status'] != 'cancelled':
        progress(item_id, 'Writing persona feedback from the recorded visit.', stage='reviewing')
        try:
            apply_review(report, clean_review(review_run(persona, perception.history(history), None, technical_analysis=plan.get('technical_analysis', False)), history, report['outcome_verification'], folder))
        except ModelRequestError as exc:
            retryable = isinstance(exc, GeminiTemporaryError)
            report['review_disposition'] = getattr(exc, 'review_disposition', 'provider_failure')
            report['review_error'] = str(exc)
        except Exception:
            report['review_disposition'] = 'processing_failure'
            report['review_error'] = 'Experience review failed. Recorded interactions remain available.'
    budget.ledger(report, history)
    report['interaction_budget'] = budget.snapshot(history, report['execution_status'])
    assess_report(report, history)
    outcome = report['objective_report']
    reason = outcome['explanation']
    if outcome['executive_status'] == 'COMPLETION UNVERIFIED' and stop_reason:
        reason = f'{stop_reason} {reason}'
    for objective in outcome['objectives']:
        if objective['steps']:
            steps = ', '.join(map(str, objective['steps']))
            progress(item_id, f"Steps {steps} · {objective['actual']}")
    label = outcome['executive_status']
    if label == 'COMPLETION UNVERIFIED':
        label = 'Task completion confirmed? No'
    progress(item_id, label + ' - ' + reason,
             task_outcome=outcome['executive_status'], task_reason=reason)
    report['case_results'] = case_results(report['cases'], report)
    db.write(folder / 'report.json', report)
    complete = report['run_status'] == 'finished' and report.get('review_disposition') in ('accepted', 'partially_accepted', 'all_rejected')
    progress(item_id, 'Persona session saved.' if complete else 'Partial session saved; inspect the report for limitations.',
             status='completed' if complete else 'failed', stage='completed' if complete else 'failed',
             report_id=folder.name,
             retryable=retryable, error=None if complete else report.get('review_error', stop_reason))
