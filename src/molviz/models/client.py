"""Model transport, request accounting and response validation."""

import base64
import json
import math
import re
import ssl
import time
import urllib.error
import urllib.request
from http.client import HTTPException

from .effort import THINKING_LEVELS, check_effort
from .providers import anthropic, compatible, deepseek, gemini, openai
from .service import ModelService
from .streaming import IncompleteReply, chat_stream, check_finish


def _http_detail(error):
    with error:
        if error.code in (400, 404, 422):
            try:
                return error.read(8192).decode("utf-8", "replace").lower()
            except (OSError, HTTPException):
                pass
    return ""


def _http_hint(code, detail):
    """Classify provider errors without copying prompts, credentials or URLs into logs."""
    if code in (400, 422):
        if "reasoning_effort" in detail or "thinking" in detail:
            return ("The endpoint rejected the thinking settings. Check the selected model's "
                    "supported effort levels in Model services.")
        if "json" in detail and ("must contain" in detail or "must include" in detail):
            return ("JSON mode requires a JSON instruction. Check that the endpoint "
                    "preserves the system message.")
        if "context" in detail or "too many tokens" in detail:
            return "The request exceeds the model context. Shorten the brief or simplify the design."
        if any(word in detail for word in ("image", "vision", "multimodal")):
            return ("The model rejected an image. Choose a vision model for this role, "
                    "or turn off thumbnail sharing and image review.")
        if any(word in detail for word in ("response_format", "json_object", "json mode")):
            return "The endpoint rejected JSON mode. Choose a model that supports JSON object output."
        return "Invalid request. Check the model's input types and support for JSON object output."
    return {
        401: "Check the API key in Model services.",
        402: "Check the provider account balance.",
        403: "Check the account's permission to use this model.",
        404: "Check the API base URL and model ID.",
        413: "The request is too large. Try a smaller image or a shorter brief.",
        429: "The provider rate or quota limit was reached. Check your quota and retry later.",
    }.get(code, "Check the provider's service status and endpoint.")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Ambiguous duplicate JSON key.")
        result[key] = value
    return result


def _finite_number(token):
    number = float(token)
    if not math.isfinite(number):
        raise ValueError("Expected a finite JSON number.")
    return number


def reported_tokens(result):
    """Keep only counts returned by the endpoint. No pricing assumptions."""
    if not isinstance(result, dict):
        return None
    data = result.get("usage") or result.get("usageMetadata")
    if not isinstance(data, dict):
        return None

    def count(*keys):
        for key in keys:
            value = data.get(key)
            if type(value) is int and 0 <= value < 10**12:
                return value
        return None

    total = count("total_tokens", "totalTokenCount")
    if total is not None:
        return total
    prompt = count("input_tokens", "prompt_tokens", "promptTokenCount")
    output = count("output_tokens", "completion_tokens", "candidatesTokenCount")
    if prompt is not None and output is not None:
        return prompt + output
    return None


class ModelClient(ModelService):
    def __init__(self, endpoint=None, model=None, *, provider="compatible", api_key_env=None,
                 api_key=None, reasoning_effort=None):
        super().__init__(endpoint, provider=provider, api_key_env=api_key_env, api_key=api_key)
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Supply the model ID served by the selected endpoint.")
        self.model = model.strip()
        self.official_deepseek = provider == "deepseek" and deepseek.official(self.base)
        if reasoning_effort is not None:
            check_effort(provider, reasoning_effort)
        elif self.official_deepseek:
            reasoning_effort = deepseek.default_effort(self.model)
        self.reasoning_effort = reasoning_effort
        self.stream = self.official_deepseek and reasoning_effort in THINKING_LEVELS
        self.last_tokens = None
        if self.protocol == "generate":
            self.url = gemini.endpoint(self.base, self.model)
        else:
            self.url = self.base + ("/messages" if self.protocol == "messages" else "/chat/completions")

    def _request(self, instructions, text, png, *, responses=False, script=False):
        headers = {"Content-Type": "application/json"}
        images = [png] if isinstance(png, str) else png or []
        if responses:
            payload = openai.payload(self.model, instructions, text, images)
        elif self.protocol == "messages":
            payload = anthropic.payload(self.model, instructions, text, images, script=script)
        elif self.protocol == "generate":
            payload = gemini.payload(instructions, text, images, script=script)
        else:
            payload = compatible.payload(self.model, instructions, text, images,
                                         script=script, compatible=self.provider == "compatible")
            if self.provider == "deepseek":
                deepseek.configure(payload, self.reasoning_effort, self.stream)

        request = urllib.request.Request(
            self.base + "/responses" if responses else self.url, json.dumps(payload).encode(), headers
        )
        return self.authorize(request)

    def ask(self, instructions, context, image=None, *, before_send=None, on_progress=None):
        return self._send(instructions, context, image, script=False, before_send=before_send,
                          on_progress=on_progress)

    def script(self, instructions, context, images=(), *, before_send=None, on_progress=None):
        """AI Studio requests Blender Python as text, independent of recipe and JSON mode."""
        return self._send(instructions, context, images, script=True, before_send=before_send,
                          on_progress=on_progress)

    def _send(self, instructions, context, image, *, script, before_send, on_progress):
        self.last_tokens = None
        images = image if isinstance(image, (list, tuple)) else (() if image is None else (image,))
        if images:
            self.require_images()
        png = [base64.b64encode(i.read_bytes()).decode("ascii") for i in images]
        text = json.dumps(context, ensure_ascii=False)
        # Read an error body once. The same diagnostic determines whether a
        # Responses-only model needs a different route and what Studio shows.
        for responses in (False, True):
            request = self._request(instructions, text, png, responses=responses, script=script)
            timeout = before_send() if before_send else (600 if self.reasoning_effort in THINKING_LEVELS else 120)
            phase = "opening the connection or waiting for response headers"
            try:
                deadline = time.monotonic() + timeout
                with urllib.request.urlopen(request, timeout=min(240, timeout) if self.stream else timeout) as response:
                    phase = "receiving the reply"
                    content_type = getattr(response, "headers", {}).get("Content-Type", "").lower()
                    if self.stream and "text/event-stream" in content_type:
                        result = chat_stream(response, deadline, on_progress)
                    else:
                        result = json.load(response)
                        choices = result.get("choices") if isinstance(result, dict) else None
                        if (self.provider == "deepseek" and isinstance(choices, list) and choices
                                and isinstance(choices[0], dict) and "finish_reason" in choices[0]):
                            check_finish(choices[0]["finish_reason"], result.get("usage"))
                    self.last_tokens = reported_tokens(result)
                break
            except urllib.error.HTTPError as exc:
                detail = _http_detail(exc)
                if (not responses and self.provider == "openai"
                        and openai.requires_responses(exc.code, detail)):
                    continue
                raise ValueError(
                    f"{self.provider} model {self.model}: HTTP {exc.code}. {_http_hint(exc.code, detail)}"
                ) from None
            except IncompleteReply as exc:
                self.last_tokens = reported_tokens({"usage": exc.usage})
                raise ValueError(f"{self.provider} model {self.model}: {exc} No automatic retry.") from None
            except (OSError, ValueError, HTTPException) as exc:
                cause = getattr(exc, "reason", exc) if isinstance(exc, urllib.error.URLError) else exc
                if isinstance(cause, TimeoutError):
                    raise ValueError(f"{self.provider} model {self.model} timed out. "
                                     "Check the time budget or choose a faster model setting.") from None
                if isinstance(cause, ssl.SSLCertVerificationError):
                    raise ValueError(f"{self.provider} TLS certificate verification failed. "
                                     "Check the endpoint, system clock and trusted certificates.") from None
                if isinstance(cause, (ssl.SSLError, ConnectionError)):
                    kind = "TLS connection" if isinstance(cause, ssl.SSLError) else "Connection"
                    raise ValueError(f"{self.provider} model {self.model}: {kind} failed while {phase}. "
                                     "Check the network or proxy. No automatic retry.") from None
                raise ValueError(
                    f"Check the {self.provider} endpoint and JSON response for {self.model} "
                    f"({type(exc).__name__})."
                ) from None

        try:
            if responses:
                answer = openai.answer(result)
            elif self.protocol == "messages":
                answer = anthropic.answer(result)
            elif self.protocol == "generate":
                answer = gemini.answer(result)
            else:
                answer = compatible.answer(result)
            answer = answer.strip()
            if script:
                return answer
            fence = re.fullmatch(
                r"```(?:json)?\s*\n(.*?)\n```", answer, flags=re.S | re.I
            )
            data = json.loads(fence[1] if fence else answer, object_pairs_hook=_unique_object,
                              parse_float=_finite_number, parse_constant=_finite_number)
        except (AttributeError, ValueError, IndexError, KeyError, TypeError, RecursionError) as exc:
            if script:
                raise ValueError(f"{self.provider} model {self.model} did not return Python text.") from None
            raise ValueError(
                f"{self.provider} model {self.model} did not return a complete JSON object."
            ) from exc
        if not isinstance(data, dict):
            raise ValueError("The model must return one JSON object.")
        return data

    def require_images(self):
        if self.official_deepseek:
            deepseek.require_images(self.model)
