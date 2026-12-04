"""Shared scheduling policy. Only the action journal and browser verifier supply evidence."""
import hashlib
import json
import os
import time

from Backend.objectives import objective_report, stages


DEFAULT_PILOT_LIMIT = 25


def dispatch_count(history):
    return sum(row.get('dispatch_state') in ('started', 'acknowledged') or
               ('dispatch_state' not in row and row.get('result') == 'executed')
               for row in history)


def interaction_counts(history, objectives):
    verified_steps = {step for o in objectives if o.get('verification_status') == 'VERIFIED'
                      and o.get('source') == 'independent endpoint' and o.get('expected','').lower().startswith('add ')
                      for step in o.get('steps', [])}
    return dict(dispatched_interactions=dispatch_count(history), decisions_generated=len(history),
                actions_attempted=sum(r.get('decision',{}).get('action') not in ('scan','stop') for r in history),
                blocked_before_dispatch=sum(r.get('action_status') == 'blocked' and r.get('dispatch_state') == 'not_dispatched' for r in history),
                actions_acknowledged=sum(r.get('dispatch_state') == 'acknowledged' for r in history),
                independently_verified_actions=len(verified_steps))


class BudgetExpired(Exception):
    pass


def fingerprint(view):
    controls = [(c.get('tag'), c.get('name'), c.get('disabled'), c.get('checked'), c.get('filled'))
                for c in view.get('controls', [])]
    return hashlib.sha256(json.dumps([view.get('url'), view.get('visible_text'), controls],
                                     ensure_ascii=False).encode()).digest()


class InteractionBudget:
    def __init__(self, instruction, ceiling, history, previous=None, *, mode="continuation"):
        if mode not in ("fixed_pilot", "adaptive", "continuation"):
            raise ValueError("Unsupported interaction budget mode")
        self.mode = mode
        costs = {'open':1, 'search':2, 'inspect':2, 'compare':3, 'product':1, 'add':2, 'cart':1, 'video':3}
        self.ceiling = ceiling
        self.initial = min(ceiling, sum(costs.get(kind, 2) for kind, _, _ in stages(instruction)))
        previous = previous or {}
        self.extensions = list(previous.get('extensions', []))
        self.limit = min(ceiling, max(self.initial, len(history), previous.get('current_budget', 0)))
        if mode == 'fixed_pilot':
            self.initial = self.limit = ceiling
            self.extensions = []
        if mode == 'continuation':
            self.initial = ceiling
            prior = previous if previous.get('mode') == mode else {}
            self.extensions = list(prior.get('extensions', []))
            self.limit = max(ceiling, prior.get('current_budget', ceiling))
        self.task = instruction
        self.objectives = []
        self.seconds = int(os.getenv('OMNI_EXECUTION_TIMEOUT_SECONDS', '600'))
        if self.seconds < 1:
            raise ValueError('OMNI_EXECUTION_TIMEOUT_SECONDS must be a positive integer.')
        self.deadline = time.monotonic() + self.seconds
        self.seen = set()
        self.stalled = 0
        self.progress_at = 0
        self.evaluated_at = 0
        self.resource = False
        self.user_boundary = False
        self.reason = ''
        self.remaining = []
        self.completed = []
        for row in history:
            self.observe(row)

    def check_time(self):
        if time.monotonic() >= self.deadline:
            self.resource = True
            self.reason = 'Execution wall-clock limit reached.'
            raise BudgetExpired(self.reason)

    def observe(self, row):
        before = row.get('model_before') or row.get('before') or {}
        after = row.get('model_after') or row.get('after') or {}
        self.seen.add(fingerprint(before))
        state = fingerprint(after)
        progressed = (row.get('result') in ('executed', 'perception_scanned') and after and state not in self.seen)
        self.seen.add(state)
        if progressed:
            self.progress_at = row.get("step", 0)
        self.stalled = 0 if progressed else self.stalled + 1

    def boundary(self, verification):
        samples = verification.evidence
        status = samples[0].get('observed', {}).get('status') if samples else None
        if status in ('consent', 'signin', 'unavailable', 'media_error'):
            self.user_boundary = status in ('consent', 'signin')
            return verification.reason
        return None

    def ledger(self, report, history):
        objectives = objective_report(report, history)['objectives']
        self.objectives = objectives
        completed = [o['expected'] for o in objectives if o['status'] == 'Completed']
        if set(completed) - set(self.completed):
            self.progress_at = len(history)
            self.stalled = 0
        self.completed = completed
        self.remaining = [o['expected'] for o in objectives if o['status'] != 'Completed']

    def decision_context(self, persona, history):
        return dict(persona, task=self.task,
                    required_objectives=[o['expected'] for o in self.objectives],
                    completed_objectives=list(self.completed), remaining_objectives=list(self.remaining),
                    interaction_budget=dict(initial=self.initial, current=self.limit,
                        dispatched=dispatch_count(history), extensions=list(self.extensions)))

    def steps(self, history, log):
        while True:
            try:
                self.check_time()
            except BudgetExpired:
                return
            count = dispatch_count(history) if self.mode != 'adaptive' else len(history)
            if self.objectives and not self.remaining:
                self.reason = 'All required objectives independently verified.'
                return
            if self.mode == 'continuation' and count >= self.limit:
                if self.stalled >= 4 or self.progress_at <= self.evaluated_at or not self.remaining:
                    self.reason = 'Continuation stopped: no recent progress toward remaining objectives.'
                    return
                self.evaluated_at = len(history)
                while self.limit <= count:
                    self.limit += 10
                    message = f'Recent observed progress; {len(self.remaining)} objectives remain. Dispatch budget extended to {self.limit}.'
                    self.extensions.append(dict(step=len(history), budget=self.limit, reason=message))
                    log(message)
            if self.mode != 'continuation' and count >= self.ceiling:
                self.resource = True
                self.reason = (f'Fixed pilot limit reached after {count} dispatched browser interactions.'
                               if self.mode == 'fixed_pilot' else 'Absolute interaction ceiling reached.')
                return
            if self.stalled >= 4:
                self.reason = 'Four consecutive attempts without a new observed state or verified objective.'
                return
            if self.mode == 'adaptive' and count >= self.limit:
                self.limit = min(self.ceiling, count + max(2, len(self.remaining)))
                reason = ('Recent interaction progress' if self.stalled == 0 else
                          'Bounded recovery after inconclusive progress')
                message = f'{reason}; {len(self.remaining)} objectives remain. Budget extended from {count} to {self.limit}.'
                self.extensions.append(dict(step=count, budget=self.limit, reason=message))
                log(message)
            yield len(history) + 1

    def snapshot(self, history, status):
        outcome = ('Blocked — User Action Required' if self.user_boundary else
                   'Task Completed' if self.completed and not self.remaining else
                   'Stopped — Resource Limit Reached' if self.resource else 'Task Not Completed')
        return dict(**interaction_counts(history, self.objectives), mode=self.mode, initial_budget=self.initial, current_budget=self.limit, absolute_ceiling=None if self.mode == "continuation" else self.ceiling,
                    extensions=list(self.extensions), extension_count=len(self.extensions),
                    total_interactions=len(history), completed=self.completed, remaining=self.remaining,
                    executed_interactions=sum(row.get('result') == 'executed' for row in history),
                    execution_status=status, outcome=outcome, timeout_seconds=self.seconds)
