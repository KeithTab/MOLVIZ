"""Model transports and role configuration for the host-side MOLVIZ agent."""

import base64
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit

from .catalog import list_models

# Protocol, API base URL and conventional authentication variable.
PROVIDERS = {
    "compatible": ("chat", "http://127.0.0.1:11434/v1", "MOLVIZ_API_KEY"),
    "openai": ("chat", "https://api.openai.com/v1", "OPENAI_API_KEY"),
    "deepseek": ("chat", "https://api.deepseek.com", "DEEPSEEK_API_KEY"),
    "anthropic": ("messages", "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY"),
    "gemini": (
        "generate",
        "https://generativelanguage.googleapis.com/v1beta",
        "GEMINI_API_KEY",
    ),
}


class ModelService:
    def __init__(
        self, endpoint=None, *, provider="compatible", api_key_env=None,
        api_key=None,
    ):
        if not isinstance(provider, str) or provider not in PROVIDERS:
            raise ValueError(f"Choose a model provider from {', '.join(PROVIDERS)}.")
        protocol, default_url, default_key = PROVIDERS[provider]
        if endpoint is None:
            endpoint = default_url
        if not isinstance(endpoint, str):
            raise ValueError("The model endpoint must be an HTTP(S) API base URL.")
        parsed = urlsplit(endpoint)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "Use an HTTP(S) API base URL without credentials or query parameters."
            )
        if api_key_env is not None and (
            not isinstance(api_key_env, str)
            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", api_key_env)
        ):
            raise ValueError("api_key_env must name an environment variable.")
        if api_key is not None and (
            not isinstance(api_key, str) or not re.fullmatch(r"[!-~]+", api_key)
        ):
            raise ValueError("Enter an API key without spaces or control characters.")
        self._api_key = api_key
        self.provider = provider
        self.protocol = protocol
        self.base = endpoint.rstrip("/")
        # A provider's ambient vendor key belongs to its own origin. A proxy can
        # explicitly choose a separate credential through api_key_env.
        same_origin = (parsed.scheme, parsed.netloc.lower()) == (
            urlsplit(default_url).scheme,
            urlsplit(default_url).netloc.lower(),
        )
        self.key_env = api_key_env
        if self.key_env is None and (provider == "compatible" or same_origin):
            self.key_env = default_key
        self.catalog_key_env = self.key_env if same_origin or api_key_env else None
        self.key_required = api_key_env is not None or (
            provider != "compatible" and same_origin
        )

    def authorize(self, request, *, catalog=False):
        key_env = self.catalog_key_env if catalog else self.key_env
        key = self._api_key or (os.environ.get(key_env) if key_env else None)
        if self.key_required and not key:
            raise ValueError(
                f"Enter an API key in Model services for {self.provider}, "
                f"or supply {self.key_env} when using the CLI."
            )
        if self.protocol == "messages":
            request.add_header("anthropic-version", "2023-06-01")
        if key:
            header = {"chat": "Authorization", "messages": "x-api-key", "generate": "x-goog-api-key"}[self.protocol]
            request.add_unredirected_header(header, "Bearer " + key if self.protocol == "chat" else key)
        return request


class ModelClient(ModelService):
    def __init__(self, endpoint=None, model=None, *, provider="compatible", api_key_env=None, api_key=None):
        super().__init__(endpoint, provider=provider, api_key_env=api_key_env, api_key=api_key)
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Supply the model ID served by the selected endpoint.")
        self.model = model.strip()
        base = self.base
        if self.protocol == "generate":
            model_id = quote(self.model.removeprefix("models/"), safe="")
            self.url = f"{base}/models/{model_id}:generateContent"
        else:
            self.url = base + (
                "/messages" if self.protocol == "messages" else "/chat/completions"
            )

    def _request(self, instructions, text, png, *, responses=False):
        headers = {"Content-Type": "application/json"}
        if responses:
            parts = [{"type": "input_text", "text": text}]
            if png is not None:
                parts.append({"type": "input_image", "image_url": "data:image/png;base64," + png})
            payload = {
                "model": self.model, "store": False, "instructions": instructions,
                "input": [{"role": "user", "content": parts}],
            }
        elif self.protocol == "messages":
            blocks = [{"type": "text", "text": text}]
            if png is not None:
                blocks.insert(
                    0,
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": png,
                        },
                    },
                )
            payload = {
                "model": self.model,
                "max_tokens": 4096,
                "system": instructions,
                "messages": [{"role": "user", "content": blocks}],
            }
        elif self.protocol == "generate":
            parts = [{"text": text}]
            if png is not None:
                parts.insert(0, {"inlineData": {"mimeType": "image/png", "data": png}})
            payload = {
                "systemInstruction": {"parts": [{"text": instructions}]},
                "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
        else:
            content = [{"type": "text", "text": text}]
            if png is not None:
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": "data:image/png;base64," + png,
                        },
                    }
                )
            payload = {
                "model": self.model,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": instructions},
                    {
                        "role": "user",
                        "content": (
                            content
                            if png is not None or self.provider == "compatible"
                            else text
                        ),
                    },
                ],
            }
            if self.provider == "compatible":
                payload["temperature"] = 0

        request = urllib.request.Request(
            self.base + "/responses" if responses else self.url, json.dumps(payload).encode(), headers
        )
        return self.authorize(request)

    def ask(self, instructions, context, image=None):
        png = (
            base64.b64encode(image.read_bytes()).decode("ascii")
            if image is not None
            else None
        )
        text = json.dumps(context, ensure_ascii=False)
        responses = False
        try:
            try:
                with urllib.request.urlopen(self._request(instructions, text, png), timeout=120) as response:
                    result = json.load(response)
            except urllib.error.HTTPError as exc:
                if self.provider != "openai" or exc.code not in {400, 404}:
                    raise
                detail = exc.read(8192).decode("utf-8", "replace").lower()
                if not any(reason in detail for reason in (
                    "not a chat model", "not supported in the v1/chat/completions",
                    "only supported in the responses", "only supported in v1/responses",
                    "use the responses api",
                )):
                    raise
                responses = True
                request = self._request(instructions, text, png, responses=True)
                with urllib.request.urlopen(request, timeout=120) as response:
                    result = json.load(response)
        except urllib.error.HTTPError as exc:
            raise ValueError(
                f"{self.provider} model {self.model}: HTTP {exc.code}. Check credentials, "
                "model access and the requested input format."
            ) from exc
        except (OSError, ValueError) as exc:
            raise ValueError(
                f"Check the {self.provider} endpoint and JSON response for {self.model}: {exc}"
            ) from exc

        try:
            if responses:
                answer = "".join(part["text"] for item in result["output"]
                                 if item.get("type") == "message" for part in item["content"]
                                 if part.get("type") == "output_text")
            elif self.protocol == "messages":
                answer = "".join(
                    b["text"] for b in result["content"] if b.get("type") == "text"
                )
            elif self.protocol == "generate":
                parts = result["candidates"][0]["content"]["parts"]
                answer = "".join(
                    p["text"] for p in parts if "text" in p and not p.get("thought")
                )
            else:
                answer = result["choices"][0]["message"]["content"]
            answer = answer.strip()
            fence = re.fullmatch(
                r"```(?:json)?\s*\n(.*?)\n```", answer, flags=re.S | re.I
            )
            data = json.loads(fence[1] if fence else answer)
        except (AttributeError, ValueError, IndexError, KeyError, TypeError) as exc:
            raise ValueError(
                f"{self.provider} model {self.model} did not return a complete JSON object."
            ) from exc
        if not isinstance(data, dict):
            raise ValueError("The model must return one JSON object.")
        return data


# Public name used by existing local integrations.
LocalModel = ModelClient


def load_models(path, *, api_keys=None):
    return model_clients(json.loads(path.read_text(encoding="utf8")), api_keys=api_keys)


def model_clients(config, *, api_keys=None, resolve=True):
    if (
        not isinstance(config, dict)
        or not config
        or set(config) - {"planner", "critic"}
    ):
        raise ValueError("The model config must contain planner and/or critic roles.")
    if api_keys is None:
        api_keys = {}
    if not isinstance(api_keys, dict) or set(api_keys) - {"planner", "critic"}:
        raise ValueError("Supply API keys by model role.")

    def client(role):
        spec = config.get(role)
        if spec is None:
            return None
        if not isinstance(spec, dict) or set(spec) - {
            "provider",
            "endpoint",
            "model",
            "api_key_env",
            "follow_latest",
        }:
            raise ValueError(
                f"Set {role} to null or a model object with model or follow_latest, provider, endpoint and optional api_key_env."
            )
        options = dict(spec, api_key=api_keys.get(role))
        try:
            follow = options.pop("follow_latest", False)
            if not isinstance(follow, bool):
                raise ValueError("follow_latest must be true or false.")
            if follow:
                options.pop("model", None)
                service = ModelService(**options)
                if not resolve:
                    return service
                models = list_models(service, role)
                newest = next((m for m in models if m["created"] is not None), None)
                if newest is None:
                    raise ValueError("No model creation dates are available. Select a model ID or a provider's rolling alias.")
                options["model"] = newest["id"]
            return ModelClient(**options)
        except ValueError as exc:
            raise ValueError(f"{role}: {exc}") from exc

    return client("planner"), client("critic")
