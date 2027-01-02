"""One bounded retry policy shared by Gemini evaluations and browser decisions."""
import json
import os
import random
import re
import time
from email.utils import parsedate_to_datetime

import httpx
from google import genai
from google.genai import types

from .reasoning import (ModelRequestError, InvalidResponse, Purpose, Reply, Turn,
                        record_retry, run_key, run_model, status_callback)


def valid_model(model):
    return bool(re.fullmatch(r'gemini-[a-z0-9][a-z0-9.-]{0,78}', model or ''))


def configured_model():
    model = run_model.get() or os.getenv('GEMINI_MODEL') or 'gemini-2.5-flash'
    if not valid_model(model):
        raise GeminiRequestError('Choose a valid Gemini model ID in Settings or set GEMINI_MODEL for the CLI.', kind='model_unavailable')
    return model


def configured_key():
    return run_key.get() or os.getenv("GEMINI_API_KEY")


class GeminiRequestError(ModelRequestError):
    pass


class InvalidModelResponse(InvalidResponse, GeminiRequestError):
    pass


def _status(exc):
    code = getattr(exc, "code", None)
    return code if type(code) is int and 100 <= code <= 599 else None


def _kind(exc):
    code = _status(exc)
    if isinstance(exc, (httpx.TimeoutException, TimeoutError)) or code == 408:
        return "timeout"
    if code in (401, 403) or (code == 400 and any(
            token in str(exc).lower() for token in ('api_key_invalid', 'api key'))):
        return "authorization"
    return {404: "model_unavailable", 429: "rate_limit"}.get(code, "provider")


def verify_access(key, model):
    """Authenticated model metadata lookup, without generating content."""
    options = types.HttpOptions(base_url='https://generativelanguage.googleapis.com', timeout=10000,
                                retry_options=types.HttpRetryOptions(attempts=1))
    try:
        with genai.Client(vertexai=False, api_key=key, http_options=options) as client:
            client.models.get(model=model)
    except Exception as exc:
        code = _status(exc)
        if _kind(exc) == "authorization":
            message = 'Gemini denied access. Check your API key and its permissions.'
        elif code == 404:
            message = 'Gemini model not found. Check the model ID in Settings.'
        elif code == 429:
            message = 'Gemini quota exceeded. Check your quota and retry later.'
        elif isinstance(exc, (httpx.TransportError, TimeoutError)):
            message = 'Network failure while contacting Gemini. Check your connection and retry.'
        else:
            message = 'Gemini could not verify this configuration. Check the model and retry.'
        raise GeminiRequestError(message, kind=_kind(exc)) from None


def notify(message):
    callback = status_callback.get()
    if callback:
        callback(message)
    else:
        print(message, flush=True)


class GeminiTemporaryError(GeminiRequestError):
    """A fresh evaluation may succeed after the provider recovers."""
    retryable = True


def retry_after(exc):
    headers = getattr(getattr(exc, 'response', None), 'headers', {}) or {}
    value = str(headers.get('retry-after') or headers.get('Retry-After') or '').strip()
    if re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value):
        return float(value)
    if value:
        try:
            return max(0, parsedate_to_datetime(value).timestamp() - time.time())
        except (ValueError, TypeError, OverflowError):
            pass
    if getattr(exc, 'code', None) == 429:
        match = re.search(r'retry(?:Delay| in)\D*(\d+(?:\.\d+)?)\s*s', str(exc), re.I)
        if match:
            return float(match.group(1))
    return None


def generate_json(contents, schema=None, decision=False):
    """Compatibility entry point for existing Gemini callers."""
    return _generate(contents, schema, decision).data


def _generate(contents, schema, decision):
    started = time.monotonic()
    key = configured_key()
    if not key:
        raise GeminiRequestError('Supply your Gemini API key for this evaluation. CLI users can set GEMINI_API_KEY.', kind='authorization')
    model = configured_model()
    setting = 'GEMINI_ACTION_TIMEOUT_SECONDS' if decision else 'GEMINI_REVIEW_TIMEOUT_SECONDS'
    timeout = max(1, min(120, float(os.getenv(setting, '30' if decision else '60'))))
    attempts = 1 + max(0, min(3, int(os.getenv('GEMINI_MAX_RETRIES', '3'))))
    options = types.HttpOptions(base_url='https://generativelanguage.googleapis.com', timeout=int(timeout * 1000),
                                retry_options=types.HttpRetryOptions(attempts=1))
    try:
        connection = genai.Client(vertexai=False, api_key=key, http_options=options)
    except Exception:
        raise GeminiRequestError('Gemini request failed. Check your API key and client configuration.') from None
    with connection as client:
        for attempt in range(attempts):
            notify(f'Connecting to Gemini AI ({model}), request {attempt + 1}/{attempts}; timeout {timeout:g}s.')
            try:
                response = client.models.generate_content(
                    model=model, contents=contents,
                    config=types.GenerateContentConfig(response_mime_type='application/json',
                                                       response_schema=schema, temperature=0.2))
                try:
                    result = json.loads(response.text)
                except (TypeError, ValueError):
                    raise InvalidModelResponse('Gemini returned an invalid JSON response.') from None
                if not isinstance(result, dict):
                    raise InvalidModelResponse('Gemini returned an invalid response structure.')
                notify(f'Gemini request {attempt + 1}/{attempts} successful.')
                return _reply(result, getattr(response, "usage_metadata", None), started)
            except InvalidModelResponse:
                notify(f'Gemini request {attempt + 1}/{attempts} returned an invalid response.')
                raise
            except Exception as exc:
                code = _status(exc)
                if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
                    cause = f'Gemini timed out waiting for a response (request timeout {timeout:g}s)'
                elif isinstance(exc, httpx.TransportError):
                    cause = 'Could not connect reliably to Gemini (network or TLS connection error)'
                else:
                    cause = f'Gemini returned HTTP {code}'
                label = cause if code or isinstance(exc, (httpx.TransportError, TimeoutError)) else 'invalid response'
                notify(f'Gemini request {attempt + 1}/{attempts} failed: {label}.')
                transient = isinstance(exc, (httpx.TransportError, TimeoutError)) or code in (408, 429, 500, 502, 503, 504)
                if os.getenv("OMNI_MANAGED_AI") == "1" and code in (400, 401, 403, 404):
                    raise GeminiRequestError("Pilot AI is temporarily unavailable. Please contact the pilot team.", kind=_kind(exc)) from None
                if _kind(exc) == "authorization":
                    raise GeminiRequestError('Gemini request failed: access denied. Check the API key and its model permissions.', kind=_kind(exc)) from None
                if code == 404:
                    raise GeminiRequestError('Gemini request failed. Choose a model available to your key in Settings.', kind=_kind(exc)) from None
                if not transient:
                    raise GeminiRequestError('Gemini rejected the request or returned invalid JSON. Check the model and API configuration.') from None
                hint = retry_after(exc)
                if code == 429 and (hint is None or hint > 10 or attempt + 1 == attempts):
                    message = ('Pilot AI has reached its free limit. Please try again later.'
                               if os.getenv('OMNI_MANAGED_AI') == '1' else
                               'Gemini quota reached. Check quota and rate limits in AI Studio before retrying.')
                    raise GeminiTemporaryError(message, kind=_kind(exc)) from None
                if hint is not None and hint > 30:
                    raise GeminiTemporaryError(f'{cause}. Gemini requested a wait of {hint:g}s. Retry after that interval.', kind=_kind(exc)) from None
                if attempt + 1 == attempts:
                    raise GeminiTemporaryError(f'{cause} after {attempts} attempts. Recorded interactions are preserved. Retry when the service is available.', kind=_kind(exc)) from None
                base = 2 ** (attempt + 1)
                delay = max(hint or 0, base + random.uniform(0, base / 2))
                notify(f'Retrying the Gemini request in {delay:.2f}s.')
                time.sleep(delay)
                record_retry()


def _reply(result, usage, started):
    def count(name):
        value = getattr(usage, name, None)
        return value if type(value) is int and value >= 0 else None

    return Reply(result, input_tokens=count("prompt_token_count"),
                 output_tokens=count("candidates_token_count"),
                 cached_tokens=count("cached_content_token_count"),
                 latency_ms=int((time.monotonic() - started) * 1000))


def _schema(schema):
    """Translate standard JSON Schema types without mutating caller-owned schemas."""
    if not schema:
        return schema
    result = dict(schema)
    if "type" in schema:
        result["type"] = schema["type"].upper()
    if "properties" in schema:
        result["properties"] = {key: _schema(value) for key, value in schema["properties"].items()}
    if "items" in schema:
        result["items"] = _schema(schema["items"])
    return result


class GeminiProvider:
    name = "gemini"

    def model(self):
        return configured_model()

    def configured(self):
        return bool(configured_key())

    def valid_model(self, model):
        return valid_model(model)

    def verify_access(self, key, model):
        verify_access(key, model)

    def respond(self, turn: Turn) -> Reply:
        contents = turn.prompt
        if turn.image is not None:
            contents = [contents, types.Part.from_bytes(data=turn.image.data, mime_type=turn.image.mime_type)]
        # Retain the legacy mobile timeout. Browser actions have a separate deadline.
        return _generate(contents, _schema(turn.schema), turn.purpose == Purpose.DECISION)


GEMINI = GeminiProvider()
