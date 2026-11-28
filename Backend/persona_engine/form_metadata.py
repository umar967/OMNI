"""Schema-derived builder metadata; no separate form validation rules."""
from .schema import UniversalPersona


def form_specification():
    from .resolver import resolve_persona
    runtime = resolve_persona({'profile':{'name':'New persona'}})
    return {'schema':UniversalPersona.model_json_schema(),
            'defaults':runtime.persona.model_dump(),
            'field_metadata':{path:{'label':path.split('.')[-1].replace('_',' ').capitalize(),
                                     'status':record.status,'execution':record.execution,
                                     'limitations':record.limitations}
                              for path,record in runtime.parameter_provenance.items()},
            'compatibility':{'executable_device':'desktop','input_method':'mouse_keyboard',
                             'viewport':{'width':1366,'height':768},
                             'unsupported_requests':'Resolve the full configuration; require_supported rejects unsupported environment/accessibility requests.',
                             'calibration_activation':False}}
