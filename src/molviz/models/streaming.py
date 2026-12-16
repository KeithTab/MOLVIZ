"""Read a DeepSeek Chat Completions stream without retaining reasoning text."""

import json
from time import monotonic


class IncompleteReply(ValueError):
    """An interrupted stream must never become executable source."""

    def __init__(self, message, usage=None):
        super().__init__(message)
        self.usage = usage


def check_finish(reason, usage):
    if reason == "length":
        raise IncompleteReply("The answer reached the model's token limit. Simplify the brief.", usage)
    if reason != "stop":
        raise IncompleteReply("The model stopped before returning a complete answer.", usage)


def chat_stream(response, deadline, on_progress=None):
    """Collect only the final answer and usage. Accept the provider's single-choice SSE format."""
    pieces = []
    usage = None
    finish = None
    size = 0
    next_update = 0
    while line := response.readline(1024 * 1024):
        now = monotonic()
        if now >= deadline:
            raise TimeoutError
        if len(line) >= 1024 * 1024:
            raise IncompleteReply("A stream event exceeded the size limit.")
        if not line.startswith(b"data:"):
            continue  # Event separators and keep-alive comments.
        if on_progress and now >= next_update:
            on_progress()
            next_update = now + 5
        data = line[5:].strip()
        if data == b"[DONE]":
            check_finish(finish, usage)
            if not pieces:
                raise IncompleteReply("The model did not return an answer.", usage)
            return {"choices": [{"message": {"content": "".join(pieces)}}], "usage": usage}
        try:
            chunk = json.loads(data)
        except (ValueError, RecursionError):
            raise IncompleteReply("The connection returned an invalid stream event.", usage) from None
        if not isinstance(chunk, dict) or chunk.get("error"):
            raise IncompleteReply("The service reported an error during generation.")
        if isinstance(chunk.get("usage"), dict):
            usage = chunk["usage"]
        choices = chunk.get("choices")
        if not choices and usage is not None:
            continue
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
            raise IncompleteReply("The model returned an invalid stream event.")
        choice = choices[0]
        finish = choice.get("finish_reason") or finish
        delta = choice.get("delta")
        if not isinstance(delta, dict):
            raise IncompleteReply("The model returned an invalid stream delta.")
        text = delta.get("content")
        if text:
            if not isinstance(text, str):
                raise IncompleteReply("Expected a text answer.")
            size += len(text)
            if size > 1024 * 1024:
                raise IncompleteReply("The model answer exceeded the size limit.")
            pieces.append(text)
    raise IncompleteReply("The connection closed before the answer was complete.", usage)
