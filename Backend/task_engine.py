"""Provider-free task validation. No readiness field is evidence of completion."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from Backend.action_safety import same_origin
from Backend.objectives import stages
from Backend.objective_interpreter import interpret
from Backend.persona_engine.resolver import resolve_persona
from Backend.task_outcomes import TaskContract, Text


class UniversalTask(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0'] = '1.0'
    method: Literal['live', 'screenshot', 'mobile']
    contract: TaskContract
    preconditions: list[Text] = Field(default_factory=list, max_length=20)


PRESETS = {
    'product-search': UniversalTask(method='live', contract=TaskContract(description='Find wireless headphones')),
    'shopping-cart': UniversalTask(method='live', contract=TaskContract(description='Add 2 beard oils to the cart')),
    'registration': UniversalTask(method='screenshot', contract=TaskContract(description='Create an account')),
    'multiply': UniversalTask(method='mobile', contract=TaskContract(description='Multiply 12 by 6')),
}


class Readiness(BaseModel):
    interpretation: dict
    status: Literal['ready', 'review_required', 'exploratory', 'blocked']
    persona: Literal['supported', 'unsupported', 'descriptive_only']
    verification: Literal['calculator', 'endpoint', 'partial', 'manual']
    reasons: list[str]
    calibration: Literal['provisional'] = 'provisional'
    active_calibration_ids: list[str] = Field(default_factory=list, max_length=0)

    def require_supported(self):
        if self.status == 'blocked':
            raise ValueError(' '.join(self.reasons))


def normalize_task(plan):
    """Lift existing dashboard plans into the same schema as presets."""
    task = UniversalTask.model_validate({
        'method': plan.get('method', 'screenshot'),
        'contract': plan.get('task_contract') or {'description': plan['instructions']},
        'preconditions': plan.get('preconditions', []),
    })
    if task.contract.description != plan['instructions'].strip():
        raise ValueError('Task contract description must match the task instructions.')
    if plan.get('task_definition') is not None and UniversalTask.model_validate(plan['task_definition']) != task:
        raise ValueError('The saved task definition conflicts with the plan.')
    preset_id = plan.get('preset_id')
    if preset_id is not None and PRESETS.get(preset_id) != task:
        raise ValueError('Unknown or modified preset. Submit the edited task as a custom task.')
    return task


def verification_coverage(task):
    """Conservative structural match only. No browser evidence exists at plan time."""
    endpoint = task.contract.endpoint
    goals = list(stages(task.contract.description))[1:]
    if not endpoint:
        return 'partial' if any(k in ('add','addition','cart','quantity') for k, _, _ in goals) else 'manual'
    bindings = {'product_search': ('search', 'query_value'), 'video_playback': ('video', 'expected_title'),
                'product_detail': ('detail', 'product_name'), 'cart_product': ('cart', 'product_name')}
    if endpoint.strategy == 'cart_items':
        requested = [item for kind, _, item in goals if kind == 'quantity']
        if (requested and len(goals) == 2 * len(requested) and
                sorted(requested) == sorted(endpoint.requested_items.items())):
            return 'endpoint'
    elif endpoint.strategy in bindings:
        kind, field = bindings[endpoint.strategy]
        expected = getattr(endpoint, field).casefold()
        kinds = ['add', 'cart'] if kind == 'cart' else [kind]
        if [k for k, _, _ in goals] == kinds and all(s.casefold() == expected for _, _, s in goals):
            return 'endpoint'
    return 'partial'


def resolve_task(task, person, url):
    """Every source is revalidated, including stored plans and preset objects."""
    task = UniversalTask.model_validate(task.model_dump() if isinstance(task, UniversalTask) else task)
    runtime = resolve_persona(person, task.contract.description)
    interpretation = interpret(task.contract.description)
    reasons = []
    support = 'supported'
    verification = 'manual'
    if task.method == 'screenshot':
        support = 'descriptive_only'
        reasons.append('Static image only. No interactions or device capabilities are exercised.')
    elif task.method == 'mobile':
        from Backend.mobile.calculator import arithmetic, calculator_persona
        keys, _ = arithmetic(task.contract.description)
        interpretation.update(needs_review=False, domains=['calculator'], goals=[dict(intent='calculate',
            text=task.contract.description, subject=''.join(keys[:-1]), constraints={},
            depends_on=None, review='')])
        calculator_persona(person, task.contract.description)
        verification = 'calculator'
    else:
        if runtime.unsupported_capabilities:
            support = 'unsupported'
            reasons.extend(i.message for i in runtime.unsupported_capabilities)
        if task.contract.endpoint and not same_origin(task.contract.endpoint.expected_url, url):
            raise ValueError('The expected endpoint must be on the starting website origin.')
        verification = verification_coverage(task)
        if verification != 'endpoint':
            reasons.append('Full objective verification is unavailable or depends on observed evidence.')
    for goal in interpretation['goals']:
        if goal['review'] and goal['review'] not in reasons:
            reasons.append(goal['review'])
    if task.method != 'live' and task.contract.endpoint:
        reasons.append('Browser endpoint verification does not apply to this method.')
    if task.preconditions:
        reasons.append('Confirm the fixture prerequisites before starting.')
    reasons.extend(task.contract.limitations)
    status = 'ready'
    if support == 'unsupported':
        status = 'blocked'
    elif interpretation['needs_review'] or task.preconditions or task.contract.limitations or (task.contract.endpoint and verification != 'endpoint'):
        status = 'review_required'
    elif verification in ('manual', 'partial'):
        status = 'exploratory'
    return Readiness(status=status, persona=support, verification=verification, reasons=reasons,
                     interpretation=interpretation)
