"""Gemini GenerateContent requests and visible response parts."""

from urllib.parse import quote


def endpoint(base, model):
    model_id = quote(model.removeprefix("models/"), safe="")
    return f"{base}/models/{model_id}:generateContent"


def payload(instructions, text, images, *, script):
    parts = [{"inlineData": {"mimeType": "image/png", "data": png}} for png in images]
    parts.append({"text": text})
    return {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "text/plain" if script else "application/json"},
    }


def answer(result):
    parts = result["candidates"][0]["content"]["parts"]
    return "".join(p["text"] for p in parts if "text" in p and not p.get("thought"))
