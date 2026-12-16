"""Resolve planner and critic profiles while keeping keys out of provenance."""

import json

from .catalog import list_models
from .client import ModelClient
from .effort import THINKING_LEVELS, check_effort, with_efforts
from .service import ModelService


def model_description(client):
    """Only public, reproducible request settings belong in job history."""
    if client is None:
        return None
    result = {"provider": getattr(client, "provider", "custom"), "model": getattr(client, "model", None)}
    if effort := getattr(client, "reasoning_effort", None):
        result["reasoning_effort"] = effort
    return result


def load_models(path, *, api_keys=None, effort=None, critic_effort=None):
    config = with_efforts(json.loads(path.read_text(encoding="utf8")), effort, critic_effort)
    return model_clients(config, api_keys=api_keys)


def model_clients(config, *, api_keys=None, resolve=True, before_send=None):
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
            "reasoning_effort",
        }:
            raise ValueError(
                f"Set {role} to null or a model object with model or follow_latest, provider, "
                "endpoint and optional api_key_env and reasoning_effort."
            )
        options = dict(spec, api_key=api_keys.get(role))
        try:
            if "reasoning_effort" in options:
                check_effort(options.get("provider"), options["reasoning_effort"])
            follow = options.pop("follow_latest", False)
            if not isinstance(follow, bool):
                raise ValueError("follow_latest must be true or false.")
            if follow:
                options.pop("model", None)
                service = ModelService(**{k: v for k, v in options.items() if k != "reasoning_effort"})
                if not resolve:
                    return service
                models = list_models(service, role, before_send=before_send) if before_send else list_models(service, role)
                newest = next((m for m in models if m["created"] is not None), None)
                if newest is None:
                    raise ValueError("No model creation dates are available. Select a model ID or a provider's rolling alias.")
                effort = options.get("reasoning_effort")
                if (effort in THINKING_LEVELS and "effort" in newest
                        and effort not in newest["effort"]["supported_levels"]):
                    raise ValueError(f"The latest model does not support {effort} effort. Choose another level.")
                options["model"] = newest["id"]
            return ModelClient(**options)
        except ValueError as exc:
            raise ValueError(f"{role}: {exc}") from exc

    return client("planner"), client("critic")
