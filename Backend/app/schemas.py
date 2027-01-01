from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import Literal
from urllib.parse import urlsplit
from Backend.interaction_budget import DEFAULT_PILOT_LIMIT
from Backend.task_outcomes import TaskContract, Text
from Backend.task_engine import PRESETS, UniversalTask

def valid_url(value):
    u = urlsplit(value)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password:
        raise ValueError('Use an http or https URL without embedded credentials.')
    return value

class PersonaInput(BaseModel):
    # Legacy request adapter only; all accepted values also enter UniversalPersona.
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=100)
    technical_skill: str = Field(default='moderate', max_length=50)
    goal: str = Field(min_length=1, max_length=2000)
    criteria: list[str] = Field(min_length=1, max_length=30)

    @field_validator('name', 'goal')
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError('This field cannot be blank.')
        return value.strip()

    @field_validator('criteria')
    @classmethod
    def clean_criteria(cls, values):
        values = [x.strip() for x in values if x.strip()]
        if not values or any(len(x)>500 for x in values):
            raise ValueError('Add at least one criterion, up to 500 characters each.')
        return list(dict.fromkeys(values))

class ProjectInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    url: str = Field(max_length=2000)
    description: str = Field(default='', max_length=2000)

    @field_validator('url')
    @classmethod
    def check_url(cls, value):
        return valid_url(value)

class LibraryBrief(BaseModel):
    model_config = ConfigDict(extra='forbid')
    persona_id: str | None = None
    observed_signals: list[str] | None = Field(default=None, max_length=24)
    objective: str = Field(min_length=1, max_length=10000, pattern=r'\S')
    method: Literal['live','mobile','screenshot'] = 'live'


class InspectionBrief(BaseModel):
    model_config = ConfigDict(extra='forbid')
    persona_id: str | None = None
    url: str = Field(max_length=2000)
    authorized: Literal[True]
    objective: str | None = Field(default=None, min_length=1, max_length=10000, pattern=r'\S')

    @field_validator('url')
    @classmethod
    def check_url(cls, value):
        return valid_url(value)


class LibrarySelection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    objective: str = Field(min_length=1, max_length=10000, pattern=r'\S')
    id: str = Field(min_length=1, max_length=80)


class PlanInput(BaseModel):
    library_selection: LibrarySelection | None = None
    task_definition: UniversalTask | None = None
    preset_id: str | None = None
    preconditions: list[Text] = Field(default_factory=list, max_length=20)

    @model_validator(mode='before')
    @classmethod
    def expand_preset(cls, value):
        if not isinstance(value, dict):
            return value
        preset_id = value.get('preset_id')
        if preset_id is not None and (not isinstance(preset_id, str) or preset_id not in PRESETS):
            raise ValueError('Unknown task preset.')
        definition = value.get('task_definition')
        task = UniversalTask.model_validate(definition) if definition is not None else PRESETS.get(preset_id)
        if task is None:
            return value
        return {'method': task.method, 'instructions': task.contract.description,
                'task_contract': task.contract.model_dump(), 'preconditions': list(task.preconditions), **value}

    method: Literal['screenshot', 'live', 'mobile'] = 'screenshot'
    url: str = Field(max_length=2000)
    instructions: str = Field(min_length=1, max_length=10000)
    persona_id: str
    screenshot_id: str | None = None
    device_serial: str | None = Field(default=None, pattern=r'^[A-Za-z0-9_-]{1,80}$')
    max_actions: int = Field(default=DEFAULT_PILOT_LIMIT, ge=1, le=60)
    project_id: str | None = None
    mode: Literal['UX'] = 'UX'
    task_contract: TaskContract | None = None

    @field_validator('url')
    @classmethod
    def check_url(cls, value, info):
        if info.data.get("method") == "mobile":
            return "Google Calculator"
        return valid_url(value)

    @field_validator('instructions')
    @classmethod
    def valid_instructions(cls, value):
        if not value.strip():
            raise ValueError('Describe the task to evaluate.')
        return value.strip()

class CaseInput(BaseModel):
    id: str = Field(min_length=1, max_length=128, pattern=r'^[a-zA-Z0-9_-]+$')
    title: str = Field(min_length=1, max_length=500)
    expected: str = Field(min_length=1, max_length=2000)
    selected: bool = True

    @field_validator('title', 'expected')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Case title and expected behavior are required.')
        return value.strip()

class PlanUpdate(BaseModel):
    cases: list[CaseInput] = Field(min_length=1, max_length=30)

class FeedbackInput(BaseModel):
    disposition: Literal['accepted','rejected','duplicate','incorrect','missed','comment']
    severity: Literal['Low','Medium','High'] | None = None
    finding_index: int | None = Field(default=None,ge=0)
    comment: str = Field(default='',max_length=2000)


class RunInput(BaseModel):
    provider: Literal["gemini","openai","anthropic","deepseek","mistral"] = "gemini"
    authorized: bool = Field(default=False, strict=True)
    technical_analysis: bool = Field(default=False, strict=True)
    plan_id: str
    model: str | None = None

class ScreenshotInput(BaseModel):
    name: str = Field(default='Screenshot', max_length=100)
    data: str = Field(max_length=14000000)

class CaptureInput(BaseModel):
    url: str = Field(max_length=2000)
    name: str = Field(default='TestLab capture', max_length=100)

    @field_validator('url')
    @classmethod
    def local_testlab(cls, value):
        u = urlsplit(valid_url(value))
        if u.hostname not in ('127.0.0.1', 'localhost') or u.port != 5173:
            raise ValueError('Live capture is limited to your local TestLab on port 5173.')
        return value
