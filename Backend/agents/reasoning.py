"""One projected turn per call. No credentials, browser handles or private plans in turns."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Protocol


class Purpose(str, Enum):
    DECISION = "decision"
    FEEDBACK = "feedback"
    ANALYSIS = "analysis"
    SCREENSHOT = "screenshot"
    MOBILE_DECISION = "mobile_decision"
    MOBILE_FEEDBACK = "mobile_feedback"


class ModelRequestError(RuntimeError):
    """Only safe messages may cross the adapter boundary."""
    retryable = False
    kind = "provider"

    def __init__(self, message, *, kind=None):
        super().__init__(message)
        if kind:
            self.kind = kind


class InvalidResponse(ModelRequestError):
    kind = "invalid_response"
    review_disposition = "invalid_response"


@dataclass(frozen=True)
class Image:
    data: bytes = field(repr=False)
    mime_type: str


@dataclass(frozen=True)
class Turn:
    purpose: Purpose
    prompt: str = field(repr=False)
    schema: dict | None = field(repr=False)
    image: Image | None = field(default=None, repr=False)
    version: int = 1


@dataclass(frozen=True)
class Reply:
    data: dict = field(repr=False)
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_tokens: int | None = None
    latency_ms: int | None = None


class Provider(Protocol):
    name: str

    def model(self) -> str: ...
    def configured(self) -> bool: ...
    def valid_model(self, model: str) -> bool: ...
    def verify_access(self, key: str, model: str) -> None: ...
    def respond(self, turn: Turn) -> Reply: ...


_provider: ContextVar[Provider | None] = ContextVar("reasoning_provider", default=None)
run_key = ContextVar("run_key", default=None)
run_model = ContextVar("run_model", default=None)
status_callback = ContextVar("model_status", default=None)
_usage = ContextVar("model_usage", default=None)


@contextmanager
def measure():
    token = _usage.set([])
    try:
        yield
    finally:
        _usage.reset(token)


def usage():
    """Missing token counts are unknown, including external assistant turns."""
    rows = _usage.get() or []
    result = {"calls": len(rows), "turns": [dict(row) for row in rows]}
    for field_name in ("input_tokens", "output_tokens", "cached_tokens"):
        values = [row.get(field_name) for row in rows]
        result[field_name] = sum(values) if values and None not in values else None
    return result


def record_retry():
    rows = _usage.get()
    if rows:
        rows[-1]["retries"] += 1


def provider() -> Provider:
    selected = _provider.get()
    if selected is None:
        from .gemini_requests import GEMINI
        return GEMINI
    return selected


@contextmanager
def using_provider(selected: Provider):
    """Explicit in-process injection only. Never load a provider from a client string."""
    token = _provider.set(selected)
    try:
        yield selected
    finally:
        _provider.reset(token)


@contextmanager
def model_override(model):
    """CLI invocations may share a process. Leave the caller's selection intact."""
    token = run_model.set(model or run_model.get())
    try:
        yield
    finally:
        run_model.reset(token)


@contextmanager
def run_context(key, model, callback):
    tokens = [(var, var.set(value)) for var, value in
              ((run_key, key), (run_model, model), (status_callback, callback))]
    try:
        yield
    finally:
        for var, token in reversed(tokens):
            var.reset(token)


def configured_model():
    return provider().model()


_FIELD_TYPES = {"string": str, "integer": int, "object": dict, "array": list}


def _check_fields(data, schema, decision):
    """Check flat fields only. Evidence validators handle individual review items."""
    required = schema.get("required", ())
    properties = schema.get("properties", {})
    if not all(key in data for key in required):
        raise InvalidResponse("The model returned an incomplete response.")
    for key, spec in properties.items():
        if key not in data:
            continue
        value = data[key]
        expected = _FIELD_TYPES.get(spec.get("type"))
        if type(value) is not expected or ("enum" in spec and value not in spec["enum"]):
            raise InvalidResponse("The model returned an invalid response field.")
    if decision:
        # Do not journal arbitrary extra fields from a model. Target checks and
        # side-effect authorization still run independently before dispatch.
        return {key: data[key] for key in properties if key in data}
    return data


def respond(turn: Turn) -> Reply:
    if not isinstance(turn.purpose, Purpose) or turn.version != 1:
        raise ModelRequestError("Unsupported reasoning request.", kind="unsupported")
    if (turn.image is not None) != (turn.purpose == Purpose.SCREENSHOT):
        raise ModelRequestError("Unexpected or missing image.", kind="unsupported")
    decision = turn.purpose in (Purpose.DECISION, Purpose.MOBILE_DECISION)
    if decision and (not turn.schema or not turn.schema.get("required")):
        raise ModelRequestError("Missing decision schema.", kind="unsupported")
    row = {"purpose":turn.purpose.value, "retries":0, "received":False}
    if _usage.get() is not None:
        _usage.get().append(row)
    try:
        reply = provider().respond(turn)
    except ModelRequestError:
        raise
    except Exception:
        raise ModelRequestError("The reasoning provider failed.") from None
    if not isinstance(reply, Reply) or not isinstance(reply.data, dict):
        raise InvalidResponse("The model returned an invalid response structure.")
    row["received"] = True
    for key in ("input_tokens", "output_tokens", "cached_tokens", "latency_ms"):
        value = getattr(reply, key)
        row[key] = value if type(value) is int and value >= 0 else None
    if turn.schema:
        data = _check_fields(reply.data, turn.schema, decision)
        return replace(reply, data=data)
    return reply


def generate_json(contents, schema=None, *, purpose: Purpose):
    if isinstance(contents, str):
        turn = Turn(purpose, contents, schema)
    else:
        prompt, image = contents
        turn = Turn(purpose, prompt, schema, image)
    return respond(turn).data
