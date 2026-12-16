"""Anthropic Messages requests and text block extraction."""


def payload(model, instructions, text, images, *, script):
    blocks = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": png}}
        for png in images
    ]
    blocks.append({"type": "text", "text": text})
    return {
        "model": model, "max_tokens": 8192 if script else 4096, "system": instructions,
        "messages": [{"role": "user", "content": blocks}],
    }


def answer(result):
    return "".join(b["text"] for b in result["content"] if b.get("type") == "text")
