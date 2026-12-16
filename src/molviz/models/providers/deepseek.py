"""DeepSeek model defaults and thinking controls on Chat Completions."""

from urllib.parse import urlsplit


def official(base):
    return urlsplit(base).netloc.lower() == "api.deepseek.com"


def default_effort(model):
    # Preserve the cost and latency of pre-1.1 Flash configurations.
    return {"deepseek-flash": "none", "deepseek-v4-pro": "high"}.get(model)


def configure(body, effort, stream):
    if not effort:
        return
    enabled = effort != "none"
    body["thinking"] = {"type": "enabled" if enabled else "disabled"}
    if enabled:
        body["reasoning_effort"] = effort
        if stream:
            body.update(stream=True, stream_options={"include_usage": True})


def require_images(model):
    if model == "deepseek-v4-pro":
        raise ValueError("DeepSeek V4 Pro accepts text only. Choose deepseek-flash for images "
                         "or disable image sharing for this role.")
