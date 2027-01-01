"""Dashboard BYOK adapters. Only operator-reviewed destinations are selectable."""
import base64
import json
import re
import time
from dataclasses import dataclass

import httpx

from .gemini_requests import GEMINI
from .reasoning import InvalidResponse, ModelRequestError, Reply, Turn, run_key, run_model, status_callback


class TemporaryFailure(ModelRequestError):
    retryable = True


@dataclass(frozen=True)
class ChatProvider:
    name: str
    endpoint: str
    prefix: str
    vision: bool = False

    def model(self):
        return run_model.get()

    def configured(self):
        return bool(run_key.get())

    def valid_model(self, model):
        return isinstance(model, str) and bool(re.fullmatch(self.prefix + r'[A-Za-z0-9][A-Za-z0-9._-]{0,78}', model))

    def verify_access(self, key, model):
        raise ModelRequestError("This provider checks access on the first generation.", kind="unsupported")

    def respond(self, turn: Turn):
        key, model = run_key.get(), self.model()
        if not key or not self.valid_model(model):
            raise ModelRequestError("Check your provider key and model.", kind="authorization")
        claude = self.name == "anthropic"
        headers = ({"x-api-key": key, "anthropic-version": "2023-06-01"} if claude
                   else {"Authorization": "Bearer " + key})
        prompt = turn.prompt + "\nReturn one JSON object only."
        if turn.schema:
            prompt += " Follow this schema: " + json.dumps(turn.schema, separators=(",", ":"))
        content = [{"type": "text", "text": prompt}]
        if turn.image:
            if not self.vision or turn.image.mime_type not in {"image/png", "image/jpeg", "image/webp"}:
                raise ModelRequestError("Unsupported screenshot format or provider.", kind="unsupported")
            data = base64.b64encode(turn.image.data).decode("ascii")
            mime = turn.image.mime_type
            content.append({"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}}
                           if claude else {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}})
        payload = {"model": model, "messages": [{"role": "user", "content": content if turn.image else prompt}]}
        if claude:
            payload["max_tokens"] = 4096
        else:
            payload["response_format"] = {"type": "json_object"}
        started = time.monotonic()
        if status_callback.get():
            status_callback.get()(f"Requesting {turn.purpose.value} from {self.name}.")
        try:
            response = httpx.post(self.endpoint, headers=headers, json=payload, timeout=60,
                                  follow_redirects=False, trust_env=False)
        except httpx.TimeoutException:
            raise TemporaryFailure("Model request timed out.", kind="timeout") from None
        except httpx.HTTPError:
            raise TemporaryFailure("Provider connection failed.") from None
        code = response.status_code
        if code in (401, 403):
            raise ModelRequestError("Provider denied access. Check the key and permissions.", kind="authorization")
        if code == 429:
            raise TemporaryFailure("Provider quota or rate limit reached.", kind="rate_limit")
        if code == 408 or code >= 500:
            raise TemporaryFailure("Provider unavailable.", kind="timeout" if code == 408 else "provider")
        if not response.is_success:
            raise ModelRequestError("Provider rejected this model or request.", kind="model_unavailable")
        try:
            obj = response.json()
            raw = ("".join(item["text"] for item in obj["content"] if item["type"] == "text")
                   if claude else obj["choices"][0]["message"]["content"])
            data = json.loads(raw)
            usage = obj.get("usage") or {}
            def count(name):
                n = usage.get(name)
                return n if type(n) is int and n >= 0 else None
            return Reply(data, count("input_tokens" if claude else "prompt_tokens"),
                         count("output_tokens" if claude else "completion_tokens"),
                         latency_ms=int((time.monotonic()-started)*1000))
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            raise InvalidResponse("The provider returned invalid JSON.") from None


PROVIDERS = {
    "gemini": GEMINI,
    "openai": ChatProvider("openai", "https://api.openai.com/v1/chat/completions", "gpt-", True),
    "anthropic": ChatProvider("anthropic", "https://api.anthropic.com/v1/messages", "claude-", True),
    "deepseek": ChatProvider("deepseek", "https://api.deepseek.com/chat/completions", "deepseek-"),
    "mistral": ChatProvider("mistral", "https://api.mistral.ai/v1/chat/completions", "mistral-"),
}
