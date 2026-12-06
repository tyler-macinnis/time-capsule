"""A stand-in for Ollama: deterministic embeddings and scripted chat replies."""

from __future__ import annotations

import json
import re
import zlib

DIMENSIONS = 64


def bag_of_words(text: str) -> list[float]:
    """Texts that share words get similar vectors; no model involved."""
    vector = [0.0] * DIMENSIONS
    for word in re.findall(r"[a-z]+", text.lower()):
        vector[zlib.crc32(word.encode()) % DIMENSIONS] += 1.0
    return vector


def tool_call(name: str, **arguments) -> dict:
    """An assistant message asking for one tool call."""
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"function": {"name": name, "arguments": arguments}}],
    }


def final(answer: str, memory_ids: list[str]) -> dict:
    """An assistant message carrying a well-formed final answer."""
    return {
        "role": "assistant",
        "content": json.dumps({"answer": answer, "memory_ids": memory_ids}),
    }


class FakeClient:
    """Implements LLMClient. Chat replies are popped from ``replies`` in order;
    an exception instance in the list is raised instead of returned."""

    def __init__(self, replies=(), models=()) -> None:
        self.replies = list(replies)
        self.models = models  # what list_models() returns, or an exception
        self.embedded: list[list[str]] = []  # one entry per embed() call
        self.chats: list[dict] = []  # one entry per chat() call

    def list_models(self):
        if isinstance(self.models, Exception):
            raise self.models
        return list(self.models)

    def embed(self, model, texts):
        self.embedded.append(list(texts))
        return [bag_of_words(t) for t in texts]

    def chat(self, model, messages, tools=None, response_format=None):
        self.chats.append(
            {
                "model": model,
                "messages": list(messages),
                "tools": tools,
                "format": response_format,
            }
        )
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
