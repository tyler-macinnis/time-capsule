"""Ollama client: request shape and error mapping, with urlopen stubbed out."""

from __future__ import annotations

import io
import json
import urllib.error

import pytest

from timecapsule.ai import client as client_module
from timecapsule.ai.client import (
    AIError,
    ModelMissing,
    OllamaClient,
    OllamaTimeout,
    OllamaUnavailable,
)


@pytest.fixture
def urlopen(monkeypatch):
    """Replace urlopen; set .result to a dict to return or an exception to raise."""

    class Stub:
        result: object = {}
        requests: list = []  # noqa: RUF012

        def __call__(self, request, timeout):
            self.requests.append((request, timeout))
            if isinstance(self.result, Exception):
                raise self.result
            body = self.result if isinstance(self.result, bytes) else None
            return io.BytesIO(body or json.dumps(self.result).encode())

    stub = Stub()
    stub.requests = []
    monkeypatch.setattr(client_module.urllib.request, "urlopen", stub)
    return stub


def test_embed_posts_texts_and_returns_vectors(urlopen):
    urlopen.result = {"embeddings": [[1.0, 0.0], [0.0, 1.0]]}

    vectors = OllamaClient().embed("nomic-embed-text", ["a", "b"])

    assert vectors == [[1.0, 0.0], [0.0, 1.0]]
    request, timeout = urlopen.requests[0]
    assert request.full_url == "http://localhost:11434/api/embed"
    payload = json.loads(request.data)
    assert payload == {"model": "nomic-embed-text", "input": ["a", "b"]}
    assert timeout == client_module.EMBED_TIMEOUT


def test_list_models_gets_the_installed_models(urlopen):
    urlopen.result = {
        "models": [
            {"name": "qwen2.5:7b", "capabilities": ["completion", "tools"]},
            {"name": "nomic-embed-text:latest", "capabilities": ["embedding"]},
            "junk",
        ]
    }

    models = OllamaClient().list_models()

    assert [m["name"] for m in models] == ["qwen2.5:7b", "nomic-embed-text:latest"]
    request, timeout = urlopen.requests[0]
    assert request.full_url == "http://localhost:11434/api/tags"
    assert request.get_method() == "GET"
    assert timeout == client_module.LIST_TIMEOUT


@pytest.mark.parametrize(
    "failure",
    [
        {"models": "none"},
        urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO()),
    ],
)
def test_list_models_failures_are_plain_ai_errors(urlopen, failure):
    urlopen.result = failure
    with pytest.raises(AIError) as caught:
        OllamaClient().list_models()
    assert type(caught.value) is AIError  # a 404 here is not a missing model


def test_chat_sends_tools_and_format_and_returns_the_message(urlopen):
    urlopen.result = {"message": {"role": "assistant", "content": "hi"}}
    tools = [{"type": "function", "function": {"name": "t"}}]

    message = OllamaClient().chat(
        "qwen2.5:7b", [{"role": "user", "content": "q"}], tools, {"type": "object"}
    )

    assert message == {"role": "assistant", "content": "hi"}
    request, timeout = urlopen.requests[0]
    payload = json.loads(request.data)
    assert request.full_url.endswith("/api/chat")
    assert payload["stream"] is False
    assert payload["tools"] == tools
    assert payload["format"] == {"type": "object"}
    assert timeout == client_module.CHAT_TIMEOUT


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (urllib.error.URLError(ConnectionRefusedError()), OllamaUnavailable),
        (ConnectionResetError(), OllamaUnavailable),
        (urllib.error.URLError(TimeoutError()), OllamaTimeout),
        (TimeoutError(), OllamaTimeout),
        (urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO()), ModelMissing),
        (urllib.error.HTTPError("u", 500, "Oops", {}, io.BytesIO()), AIError),
    ],
)
def test_failures_become_typed_errors(urlopen, failure, expected):
    urlopen.result = failure
    with pytest.raises(expected):
        OllamaClient().chat("qwen2.5:7b", [])


def test_model_missing_names_the_model(urlopen):
    urlopen.result = urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO())
    with pytest.raises(ModelMissing) as caught:
        OllamaClient().embed("no-such-model", ["x"])
    assert caught.value.model == "no-such-model"


@pytest.mark.parametrize(
    "body", [b"not json", b"[]", b'{"embeddings": [[1.0]]}', b'{"nothing": true}']
)
def test_unexpected_responses_raise_ai_error(urlopen, body):
    urlopen.result = body
    with pytest.raises(AIError):
        OllamaClient().embed("nomic-embed-text", ["a", "b"])
