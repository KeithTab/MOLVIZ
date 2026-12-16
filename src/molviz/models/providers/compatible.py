"""Shared Chat Completions format for local and hosted endpoints."""

import re


def payload(model, instructions, text, images, *, script, compatible):
    # JSON-mode APIs check the messages even for an image-only brief.
    if not script and not re.search(r"\bjson\b", instructions, re.I):
        instructions += " Return a single JSON object."
    content = [{"type": "text", "text": text}]
    for png in images:
        content.append({"type": "image_url", "image_url": {"url": "data:image/png;base64," + png}})
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": content if images or compatible else text},
        ],
    }
    if not script:
        body["response_format"] = {"type": "json_object"}
    if compatible:
        body["temperature"] = 0
    return body


def answer(result):
    return result["choices"][0]["message"]["content"]
