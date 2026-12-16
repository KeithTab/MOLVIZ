"""List the models visible to the current account on its selected API endpoint."""

from datetime import datetime, timezone
import json
import math
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .effort import THINKING_LEVELS


def _created(row):
    value = row.get("created_at") or row.get("created")
    if type(value) in (int, float) and math.isfinite(value):
        return value
    if isinstance(value, str):
        try:
            date = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return (date if date.tzinfo else date.replace(tzinfo=timezone.utc)).timestamp()
        except (ValueError, OverflowError, OSError):
            pass
    return None


def _entry(row, service, role):
    if not isinstance(row, dict):
        return None
    model = row.get("name" if service.protocol == "generate" else "id")
    if not isinstance(model, str) or not model.strip():
        return None
    model = model.removeprefix("models/") if service.protocol == "generate" else model
    methods = row.get("supportedGenerationMethods")
    if methods is not None and (not isinstance(methods, list) or "generateContent" not in methods):
        return None
    if service.provider == "openai" and (
        model.startswith(("text-embedding-", "whisper-", "tts-", "dall-e-", "gpt-image-", "omni-moderation-", "sora-"))
        or any(word in model.split("-") for word in ("realtime", "transcribe", "tts"))
    ):
        return None
    architecture = row.get("architecture")
    if not isinstance(architecture, dict):
        architecture = {}
    outputs = row.get("output_modalities") or architecture.get("output_modalities")
    if isinstance(outputs, list) and "text" not in outputs:
        return None
    modalities = row.get("input_modalities") or architecture.get("input_modalities")
    vision = "image" in modalities if isinstance(modalities, list) else None
    capabilities = row.get("capabilities")
    if vision is None and isinstance(capabilities, dict):
        image = capabilities.get("image_input")
        if isinstance(image, dict) and isinstance(image.get("supported"), bool):
            vision = image["supported"]
    if role == "critic" and vision is False:
        return None
    entry = {"id": model, "vision": vision, "created": _created(row)}
    effort = row.get("effort")
    if service.provider == "deepseek" and isinstance(effort, dict):
        levels = effort.get("supported_levels")
        if isinstance(levels, list):
            supported = [level for level in THINKING_LEVELS if level in levels]
            entry["effort"] = {"supported_levels": supported}
            if effort.get("default_level") in supported:
                entry["effort"]["default_level"] = effort["default_level"]
    return entry


def list_models(service, role, *, before_send=None):
    query = {"limit": 100} if service.protocol == "messages" else {}
    if service.protocol == "generate":
        query["pageSize"] = 100
    seen, entries = set(), {}
    deadline = monotonic() + 30
    for _ in range(100):
        url = service.base + "/models"
        if query:
            url += "?" + urlencode(query)
        request = service.authorize(Request(url, headers={"Accept": "application/json"}), catalog=True)
        try:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ValueError("The endpoint took too long to list its models.")
            if before_send:
                remaining = min(remaining, before_send())
            with urlopen(request, timeout=min(12, remaining)) as response:
                body = response.read(4 * 1024 * 1024 + 1)
            if len(body) > 4 * 1024 * 1024:
                raise ValueError("Model catalog response is too large.")
            page = json.loads(body)
        except HTTPError as exc:
            raise ValueError(f"Model list returned HTTP {exc.code}. Check the endpoint, API key and model-list access.") from None
        except (OSError, URLError, json.JSONDecodeError):
            raise ValueError("Could not read the model list. Check the endpoint and connection.") from None
        rows = page.get("models" if service.protocol == "generate" else "data") if isinstance(page, dict) else None
        if not isinstance(rows, list):
            raise ValueError("The endpoint did not return a supported model list.")
        for row in rows:
            entry = _entry(row, service, role)
            if entry:
                entries.setdefault(entry["id"], entry)
        if service.protocol == "generate":
            cursor = page.get("nextPageToken")
            param = "pageToken"
        elif service.protocol == "messages" and page.get("has_more"):
            cursor = page.get("last_id")
            if not cursor:
                raise ValueError("Incomplete model-list pagination.")
            param = "after_id"
        else:
            cursor = None
        if not cursor:
            return sorted(entries.values(), key=lambda item: item["created"] or 0, reverse=True)
        if not isinstance(cursor, str) or cursor in seen:
            raise ValueError("Invalid model-list pagination.")
        seen.add(cursor)
        query[param] = cursor
    raise ValueError("Model-list pagination limit reached.")
