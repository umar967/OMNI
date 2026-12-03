"""Shared scheduling policy. Only the action journal and browser verifier supply evidence."""
import hashlib
import json
import os
import time

from Backend.objectives import objective_report, stages


class BudgetExpired(Exception):
    pass


def fingerprint(view):
    controls = [(c.get('tag'), c.get('name'), c.get('disabled'), c.get('checked'), c.get('filled'))
                for c in view.get('controls', [])]
    return hashlib.sha256(json.dumps([view.get('url'), view.get('visible_text'), controls],
                                     ensure_ascii=False).encode()).digest()


class InteractionBudget:
    def __init__(self, instruction, ceiling, history, previous=None):
        costs = {'open':1, 'search':2, 'inspect':2, 'compare':3, 'product':1, 'add':2, 'cart':1, 'video':3}
        self.ceiling = ceiling
        self.initial = min(ceiling, sum(costs.get(kind, 2) for kind, _, _ in stages(instruction)))
        previous = previous or {}
        self.extensions = list(previous.get('extensions', []))
        self.limit = min(ceiling, max(self.initial, len(history), previous.get('current_budget', 0)))
        self.seconds = int(os.getenv('OMNI_EXECUTION_TIMEOUT_SECONDS', '600'))
        if self.seconds < 1:
            raise ValueError('OMNI_EXECUTION_TIMEOUT_SECONDS must be a positive integer.')
        self.deadline = time.monotonic() + self.seconds
        self.seen = set()
        self.stalled = 0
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
        completed = [o['expected'] for o in objectives if o['status'] == 'Completed']
        if set(completed) - set(self.completed):
            self.stalled = 0
        self.completed = completed
        self.remaining = [o['expected'] for o in objectives if o['status'] != 'Completed']

    def steps(self, history, log):
        while True:
            try:
                self.check_time()
            except BudgetExpired:
                return
            count = len(history)
            if count >= self.ceiling:
                self.resource = True
                self.reason = 'Absolute interaction ceiling reached.'
                return
            if self.stalled >= 4:
                self.reason = 'Four consecutive attempts without a new observed state or verified objective.'
                return
            if count >= self.limit:
                self.limit = min(self.ceiling, count + max(2, len(self.remaining)))
                reason = ('Recent interaction progress' if self.stalled == 0 else
                          'Bounded recovery after inconclusive progress')
                message = f'{reason}; {len(self.remaining)} objectives remain. Budget extended from {count} to {self.limit}.'
                self.extensions.append(dict(step=count, budget=self.limit, reason=message))
                log(message)
            yield count + 1

    def snapshot(self, history, status):
        outcome = ('Blocked — User Action Required' if self.user_boundary else
                   'Task Completed' if self.completed and not self.remaining else
                   'Stopped — Resource Limit Reached' if self.resource else 'Task Not Completed')
        return dict(initial_budget=self.initial, current_budget=self.limit, absolute_ceiling=self.ceiling,
                    extensions=list(self.extensions), extension_count=len(self.extensions),
                    total_interactions=len(history), completed=self.completed, remaining=self.remaining,
                    executed_interactions=sum(row.get('result') == 'executed' for row in history),
                    execution_status=status, outcome=outcome, timeout_seconds=self.seconds)
