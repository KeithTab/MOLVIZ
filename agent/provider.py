"""Model transports and role configuration for the host-side MOLVIZ agent."""

import base64
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit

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


class ModelClient:
    def __init__(
        self, endpoint=None, model=None, *, provider="compatible", api_key_env=None
    ):
        if not isinstance(provider, str) or provider not in PROVIDERS:
            raise ValueError(f"Choose a model provider from {', '.join(PROVIDERS)}.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Supply the model ID served by the selected endpoint.")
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
                "Use an HTTP(S) API base URL. Pass credentials via api_key_env."
            )
        if api_key_env is not None and (
            not isinstance(api_key_env, str)
            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", api_key_env)
        ):
            raise ValueError("api_key_env must name an environment variable.")
        self.provider = provider
        self.protocol = protocol
        self.model = model.strip()
        base = endpoint.rstrip("/")
        if protocol == "generate":
            model_id = quote(self.model.removeprefix("models/"), safe="")
            self.url = f"{base}/models/{model_id}:generateContent"
        else:
            self.url = base + (
                "/messages" if protocol == "messages" else "/chat/completions"
            )
        # A provider's ambient vendor key belongs to its own origin. A proxy can
        # explicitly choose a separate credential through api_key_env.
        same_origin = (parsed.scheme, parsed.netloc.lower()) == (
            urlsplit(default_url).scheme,
            urlsplit(default_url).netloc.lower(),
        )
        self.key_env = api_key_env
        if self.key_env is None and (provider == "compatible" or same_origin):
            self.key_env = default_key
        self.key_required = api_key_env is not None or (
            provider != "compatible" and same_origin
        )

    def _request(self, instructions, text, png):
        headers = {"Content-Type": "application/json"}
        key = os.environ.get(self.key_env) if self.key_env else None
        if self.key_required and not key:
            raise ValueError(f"Set {self.key_env} for the {self.provider} model.")
        if self.protocol == "messages":
            headers["anthropic-version"] = "2023-06-01"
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
            key_header = "x-api-key"
        elif self.protocol == "generate":
            parts = [{"text": text}]
            if png is not None:
                parts.insert(0, {"inlineData": {"mimeType": "image/png", "data": png}})
            payload = {
                "systemInstruction": {"parts": [{"text": instructions}]},
                "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
            key_header = "x-goog-api-key"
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
            key_header = "Authorization"
            if key:
                key = "Bearer " + key

        request = urllib.request.Request(
            self.url, json.dumps(payload).encode(), headers
        )
        if key:
            request.add_unredirected_header(key_header, key)
        return request

    def ask(self, instructions, context, image=None):
        png = (
            base64.b64encode(image.read_bytes()).decode("ascii")
            if image is not None
            else None
        )
        request = self._request(
            instructions, json.dumps(context, ensure_ascii=False), png
        )
        try:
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
            if self.protocol == "messages":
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


def load_models(path):
    config = json.loads(path.read_text(encoding="utf8"))
    if (
        not isinstance(config, dict)
        or not config
        or set(config) - {"planner", "critic"}
    ):
        raise ValueError("The model config must contain planner and/or critic roles.")

    def client(role):
        spec = config.get(role)
        if spec is None:
            return None
        if not isinstance(spec, dict) or set(spec) - {
            "provider",
            "endpoint",
            "model",
            "api_key_env",
        }:
            raise ValueError(
                f"Set {role} to null or a model object with provider, model, endpoint or api_key_env."
            )
        try:
            return ModelClient(**spec)
        except ValueError as exc:
            raise ValueError(f"{role}: {exc}") from exc

    return client("planner"), client("critic")
