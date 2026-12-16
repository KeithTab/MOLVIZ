"""Responses API fallback for OpenAI models that require it."""

_RESPONSES_ONLY = (
    "not a chat model", "not supported in the v1/chat/completions",
    "only supported in the responses", "only supported in v1/responses",
    "use the responses api",
)


def requires_responses(status, detail):
    return status in {400, 404} and any(reason in detail for reason in _RESPONSES_ONLY)


def payload(model, instructions, text, images):
    parts = [{"type": "input_text", "text": text}]
    for png in images:
        parts.append({"type": "input_image", "image_url": "data:image/png;base64," + png})
    return {
        "model": model, "store": False, "instructions": instructions,
        "input": [{"role": "user", "content": parts}],
    }


def answer(result):
    return "".join(part["text"] for item in result["output"]
                   if item.get("type") == "message" for part in item["content"]
                   if part.get("type") == "output_text")
