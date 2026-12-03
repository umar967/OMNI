"""One bounded retry policy shared by Gemini evaluations and browser decisions."""
import json
import os
import random
import re
import time
from contextvars import ContextVar
from email.utils import parsedate_to_datetime

import httpx
from google import genai
from google.genai import types

status_callback = ContextVar('gemini_status', default=None)
run_key = ContextVar("gemini_run_key", default=None)
run_model = ContextVar("gemini_run_model", default=None)


def valid_model(model):
    return bool(re.fullmatch(r'gemini-[a-z0-9][a-z0-9.-]{0,78}', model or ''))


def configured_model():
    model = run_model.get() or os.getenv('GEMINI_MODEL') or 'gemini-2.5-flash'
    if not valid_model(model):
        raise GeminiRequestError('Choose a valid Gemini model ID in Settings or set GEMINI_MODEL for the CLI.')
    return model


def configured_key():
    return run_key.get() or os.getenv("GEMINI_API_KEY")


class ModelRequestError(RuntimeError):
    """Safe to show in the UI; never includes API response bodies or credentials."""


class GeminiRequestError(ModelRequestError):
    pass


class InvalidModelResponse(GeminiRequestError):
    review_disposition = 'invalid_response'


def verify_access(key, model):
    """Authenticated model metadata lookup, without generating content."""
    options = types.HttpOptions(base_url='https://generativelanguage.googleapis.com', timeout=10000,
                                retry_options=types.HttpRetryOptions(attempts=1))
    try:
        with genai.Client(vertexai=False, api_key=key, http_options=options) as client:
            client.models.get(model=model)
    except Exception as exc:
        code = getattr(exc, 'code', None)
        if code in (401, 403) or (code == 400 and ('API_KEY_INVALID' in str(exc) or 'api key' in str(exc).lower())):
            message = 'Gemini denied access. Check your API key and its permissions.'
        elif code == 404:
            message = 'Gemini model not found. Check the model ID in Settings.'
        elif code == 429:
            message = 'Gemini quota exceeded. Check your quota and retry later.'
        elif isinstance(exc, (httpx.TransportError, TimeoutError)):
            message = 'Network failure while contacting Gemini. Check your connection and retry.'
        else:
            message = 'Gemini could not verify this configuration. Check the model and retry.'
        raise GeminiRequestError(message) from None


def notify(message):
    callback = status_callback.get()
    if callback:
        callback(message)
    else:
        print(message, flush=True)


class GeminiTemporaryError(GeminiRequestError):
    """A fresh evaluation may succeed after the provider recovers."""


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
    key = configured_key()
    if not key:
        raise GeminiRequestError('Supply your Gemini API key for this evaluation. CLI users can set GEMINI_API_KEY.')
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
                return result
            except InvalidModelResponse:
                notify(f'Gemini request {attempt + 1}/{attempts} returned an invalid response.')
                raise
            except Exception as exc:
                code = getattr(exc, 'code', None)
                if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
                    cause = f'Gemini timed out waiting for a response (request timeout {timeout:g}s)'
                elif isinstance(exc, httpx.TransportError):
                    cause = 'Could not connect reliably to Gemini (network or TLS connection error)'
                else:
                    cause = f'Gemini returned HTTP {code}'
                label = cause if code or isinstance(exc, (httpx.TransportError, TimeoutError)) else 'invalid response'
                notify(f'Gemini request {attempt + 1}/{attempts} failed: {label}.')
                transient = isinstance(exc, (httpx.TransportError, TimeoutError)) or code in (408, 429, 500, 502, 503, 504)
                if code in (401, 403) or (code == 400 and ('API_KEY_INVALID' in str(exc) or 'API key' in str(exc))):
                    raise GeminiRequestError('Gemini request failed: access denied. Check the API key and its model permissions.') from None
                if code == 404:
                    raise GeminiRequestError('Gemini request failed. Choose a model available to your key in Settings.') from None
                if not transient:
                    raise GeminiRequestError('Gemini rejected the request or returned invalid JSON. Check the model and API configuration.') from None
                hint = retry_after(exc)
                if code == 429 and (hint is None or hint > 10 or attempt + 1 == attempts):
                    raise GeminiTemporaryError('Gemini quota reached. Check quota and rate limits in AI Studio before retrying.') from None
                if hint is not None and hint > 30:
                    raise GeminiTemporaryError(f'{cause}. Gemini requested a wait of {hint:g}s. Retry after that interval.') from None
                if attempt + 1 == attempts:
                    raise GeminiTemporaryError(f'{cause} after {attempts} attempts. Recorded interactions are preserved. Retry when the service is available.') from None
                base = 2 ** (attempt + 1)
                delay = max(hint or 0, base + random.uniform(0, base / 2))
                notify(f'Retrying the Gemini request in {delay:.2f}s.')
                time.sleep(delay)
