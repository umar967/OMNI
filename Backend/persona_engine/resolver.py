"""Normalize all persona sources without interpreting demographics as abilities."""
from copy import deepcopy
from typing import Literal, Any

from pydantic import Field

from .schema import Contract, UniversalPersona

SKILLS = {'low': 'beginner', 'basic': 'beginner', 'beginner': 'beginner',
          'moderate': 'intermediate', 'intermediate': 'intermediate',
          'high': 'advanced', 'advanced': 'advanced', 'expert': 'advanced'}


def migrate_legacy(data):
    """Pure migration; historical files and unsupported legacy extras stay untouched."""
    skill = data.get('technical_skill', data.get('technical_level', 'moderate'))
    familiarity = data.get('website_familiarity', 'unspecified')
    if familiarity == 'Has never used this website':
        familiarity = 'first_visit'
    notes = []
    if familiarity not in ('unspecified', 'first_visit', 'occasional', 'frequent'):
        notes.append(f'Legacy familiarity retained as text: {familiarity}')
        familiarity = 'unspecified'
    return UniversalPersona.model_validate({
        'profile': {'name': data.get('name'), 'description': data.get('description', ''),
                    'technical_experience': SKILLS.get(skill, skill),
                    'website_familiarity': familiarity,
                    'navigation': {'notes': data.get('behavior_preferences', [])},
                    'task_context': {'default_goal': data.get('goal'),
                                     'criteria': data.get('criteria', ['Clarity of labels and feedback'])}},
        'provenance': {'origin': 'legacy', 'source': 'Legacy OMNI persona', 'notes': notes}})


class CapabilityIssue(Contract):
    path: str
    message: str


class EngineParameters(Contract):
    version: Literal['foundation-1'] = 'foundation-1'
    policy_mode: Literal['legacy_passthrough', 'neutral_passthrough', 'provisional_pilot_v1'] = 'legacy_passthrough'
    parameter_status: Literal['provisional'] = 'provisional'
    behavioral_simulation_enabled: Literal[False] = False
    # No client-supplied artifact is trusted or activated by this foundation.
    active_calibration_ids: list[str] = Field(default_factory=list, max_length=0)


class ParameterProvenance(Contract):
    value: Any = None
    status: Literal['calibrated','research-informed','provisional','unsupported','engineering_constraint']
    execution: Literal['descriptive','session_policy','enforced','unsupported']
    source: str = 'OMNI schema default or explicit profile setting'
    dataset_version: str | None = None
    artifact_references: list[dict] = Field(default_factory=list)
    population: str = 'Unvalidated; no empirical population inference'
    context: str = 'Development-stage black-box UX testing'
    estimation_method: str = 'No statistical fitting'
    limitations: list[str] = Field(default_factory=lambda:['No human behavioral validation is active.'])


class RuntimeProfile(Contract):
    persona: UniversalPersona
    task: str | None = None
    engine: EngineParameters = Field(default_factory=EngineParameters)
    unsupported_capabilities: list[CapabilityIssue] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    parameter_provenance: dict[str, ParameterProvenance] = Field(default_factory=dict)

    def require_supported(self):
        if self.unsupported_capabilities:
            raise ValueError('; '.join(f'{x.path}: {x.message}' for x in self.unsupported_capabilities))
        return self


def resolve_persona(data, task=None, *, calibration_registry=None):
    if isinstance(data, UniversalPersona):
        persona = UniversalPersona.model_validate(data.model_dump())
    elif 'universal_persona' in data:
        persona = UniversalPersona.model_validate(data['universal_persona'])
    elif 'schema_version' in data or 'profile' in data:
        persona = UniversalPersona.model_validate(data)
    else:
        persona = migrate_legacy(data)
    profile = persona.profile
    if calibration_registry is not None:
        for artifact in persona.calibration:
            calibration_registry.check(artifact)
    issues = []
    def unsupported(path, message):
        issues.append(CapabilityIssue(path=path, message=message))
    env = profile.environment
    if env.device != 'desktop':
        unsupported('profile.environment.device', 'The current runner supports desktop only; device emulation is not implemented.')
    if env.input_method != 'mouse_keyboard':
        unsupported('profile.environment.input_method', 'The current runner requires mouse_keyboard; touch and keyboard-only execution are not implemented.')
    if env.viewport.width != 1366 or env.viewport.height != 768:
        unsupported('profile.environment.viewport', 'The current live runner uses 1366x768; configurable viewports are not implemented.')
    access = profile.accessibility
    if access.screen_reader_required:
        unsupported('profile.accessibility.screen_reader_required', 'Screen-reader execution is not implemented.')
    if access.reduced_motion_required:
        unsupported('profile.accessibility.reduced_motion_required', 'Reduced-motion emulation is not implemented.')
    if access.visual_requirements:
        unsupported('profile.accessibility.visual_requirements', 'Visual requirements can be recorded but are not enforced by the current runner.')
    for key, value, default in [('display_scale',env.display_scale,1),('zoom',env.zoom,1),('network',env.network,'default')]:
        if value != default:
            unsupported('profile.environment.'+key, 'Requested environment emulation is not implemented.')
    for key, value in [('text_scale',access.text_scale != 1),('assistive_technology',access.assistive_technology),
                       ('motor_requirements',access.motor_requirements)]:
        if value:
            unsupported('profile.accessibility.'+key, 'Requested accessibility execution is not implemented.')
    if task is not None and (not isinstance(task, str) or not task.strip() or len(task) > 10000):
        raise ValueError('Task override must be nonblank text of at most 10000 characters.')
    provenance = {}
    def walk(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                walk(child, path+'.'+key)
            return
        status, execution = 'provisional', 'descriptive'
        if path.startswith(('profile.environment.', 'profile.accessibility.')):
            status, execution = 'engineering_constraint', 'enforced'
        if path == 'profile.accessibility.notes':
            status, execution = 'provisional', 'descriptive'
        if path.startswith('profile.perception.'):
            execution = 'session_policy' if path.split('.')[-1] in ('attention','text_budget','scanning','max_scan_passes','policy_reference','discovered_control_retention') else 'descriptive'
        if any(i.path == path for i in issues):
            status, execution = 'unsupported', 'unsupported'
        references = [{'artifact_id':a.artifact_id,'artifact_version':a.artifact_version,
                       'declared_status':a.status,'dataset':a.dataset,'dataset_version':a.dataset_version,
                       'data_kind':a.data_kind,'source':a.source,'active':False}
                      for a in persona.calibration if path in a.parameter_paths]
        provenance[path] = ParameterProvenance(value=deepcopy(value),status=status,execution=execution,
                                             artifact_references=references)
    walk(profile.model_dump(), 'profile')
    return RuntimeProfile(persona=persona, task=task.strip() if task else profile.task_context.default_goal,
                          parameter_provenance=provenance,
                          unsupported_capabilities=issues,
                          warnings=['Attention activation depends on the session perception policy; navigation and recovery remain descriptive.',
                                    'Calibration references are declarations, not verified or active human calibration.'])


def compatibility_record(data, item_id=None):
    """Flat fields keep the current UI/agents working; canonical data is authoritative."""
    runtime = resolve_persona(data)
    p = runtime.persona.profile
    legacy = deepcopy(data) if isinstance(data, dict) and 'profile' not in data else {}
    legacy.update(name=p.name, description=p.description,
                  technical_skill={'beginner': 'basic', 'intermediate': 'moderate', 'advanced': 'advanced'}[p.technical_experience],
                  goal=p.task_context.default_goal or 'Explore the website', criteria=p.task_context.criteria,
                  universal_persona=runtime.persona.model_dump(),
                  persona_validation={'runtime_supported': not runtime.unsupported_capabilities,
                                      'unsupported_capabilities': [i.model_dump() for i in runtime.unsupported_capabilities],
                                      'warnings': runtime.warnings})
    if item_id is not None:
        legacy['id'] = item_id
    return legacy


def agent_persona(data, task=None):
    """Legacy prompt projection; internal contracts must not activate policies by prompt."""
    if isinstance(data, RuntimeProfile):
        p = data.persona.profile
        result = {'name':p.name, 'description':p.description,
                  'technical_skill':{'beginner':'basic','intermediate':'moderate','advanced':'advanced'}[p.technical_experience],
                  'website_familiarity':p.website_familiarity,
                  'goal':p.task_context.default_goal or 'Explore the website', 'criteria':list(p.task_context.criteria),
                  'behavior_preferences':list(p.navigation.notes)}
        if task or data.task:
            result['task'] = task or data.task
        return result
    runtime = resolve_persona(data, task)
    result = compatibility_record(data)
    result.pop('universal_persona', None)
    result.pop('persona_validation', None)
    result.pop('runtime_profile', None)
    if runtime.task:
        result['task'] = runtime.task
    result.setdefault('behavior_preferences', runtime.persona.profile.navigation.notes)
    return result
