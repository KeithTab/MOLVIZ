"""Endpoint validation and per-origin credentials shared by all providers."""

import os
import re
from urllib.parse import urlsplit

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
