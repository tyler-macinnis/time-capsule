"""Claude client: message translation, request shape, and error mapping,
with the Anthropic SDK client stubbed out (no network, no key)."""

from __future__ import annotations

import os
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from fakes import final, tool_call

from timecapsule.ai import claude
from timecapsule.ai.ask import ANSWER_SCHEMA, ask
from timecapsule.ai.claude import ClaudeClient, ClaudeError, load_key, save_key
from timecapsule.ai.tools import TOOL_SPECS


def text(value: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=value)


def tool_use(id: str, name: str, **input) -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", id=id, name=name, input=input)


def response(*blocks, stop_reason: str = "end_turn") -> SimpleNamespace:
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason)


@pytest.fixture
def sdk(monkeypatch):
    """Replace anthropic.Anthropic; returns the stub, which records requests
    and answers them from ``replies`` (an exception is raised instead)."""
    # credentials: what the SDK finds by itself, such as an `ant auth login`.
    stub = SimpleNamespace(requests=[], replies=[], init=[], models=[], credentials=None)

    def create(**request):
        stub.requests.append(request)
        reply = stub.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def client(**kwargs):
        stub.init.append(kwargs)
        return SimpleNamespace(
            api_key=kwargs.get("api_key"),
            auth_token=None,
            credentials=stub.credentials,
            beta=SimpleNamespace(messages=SimpleNamespace(create=create)),
            models=SimpleNamespace(list=lambda: iter(stub.models)),
        )

    monkeypatch.setattr(anthropic, "Anthropic", client)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    save_key("test-key")
    return stub


def test_key_is_saved_beside_the_database_and_not_in_settings(temp_storage, db):
    assert load_key() == ""
    save_key("  abc123\n")
    assert load_key() == "abc123"
    assert (temp_storage / claude.KEY_NAME).read_text() == "abc123"
    assert "abc123" not in str(db.get_settings())  # settings go into backups


def test_history_is_translated_to_anthropic_messages():
    call = tool_call("search_memories", query="beach")
    call["tool_calls"][0]["id"] = "t1"
    call["tool_calls"].append(
        {"id": "t2", "function": {"name": "get_memory", "arguments": {"id": "m1"}}}
    )
    system, messages = claude._convert(
        [
            {"role": "system", "content": "Be brief."},
            {"role": "user", "content": "Beach?"},
            call,
            {"role": "tool", "tool_name": "search_memories", "content": '{"a": 1}'},
            {"role": "tool", "tool_name": "get_memory", "content": '{"b": 2}'},
            {"role": "assistant", "content": ""},
            {"role": "user", "content": "Try again."},
        ]
    )

    assert system == "Be brief."
    assert messages == [
        {"role": "user", "content": "Beach?"},
        {
            "role": "assistant",
            "content": [
                {
                    "type": "tool_use",
                    "id": "t1",
                    "name": "search_memories",
                    "input": {"query": "beach"},
                },
                {
                    "type": "tool_use",
                    "id": "t2",
                    "name": "get_memory",
                    "input": {"id": "m1"},
                },
            ],
        },
        # Both results in one user message, matched to the calls in order.
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "t1", "content": '{"a": 1}'},
                {"type": "tool_result", "tool_use_id": "t2", "content": '{"b": 2}'},
            ],
        },
        # An empty assistant turn would be rejected by the API.
        {"role": "assistant", "content": [{"type": "text", "text": "(no reply)"}]},
        {"role": "user", "content": "Try again."},
    ]


def test_chat_sends_tools_and_returns_tool_calls(sdk):
    sdk.replies = [
        response(
            SimpleNamespace(type="thinking", thinking=""),
            text("Looking."),
            tool_use("t1", "search_memories", query="beach"),
            stop_reason="tool_use",
        )
    ]

    reply = ClaudeClient().chat(
        "claude-opus-5-5",
        [{"role": "system", "content": "S"}, {"role": "user", "content": "Q"}],
        tools=TOOL_SPECS,
    )

    assert reply == {
        "role": "assistant",
        "content": "Looking.",
        "tool_calls": [
            {
                "id": "t1",
                "function": {"name": "search_memories", "arguments": {"query": "beach"}},
            }
        ],
    }
    assert sdk.init == [{"api_key": "test-key", "timeout": 180.0}]
    request = sdk.requests[0]
    assert request["model"] == "claude-opus-5-5"
    assert request["system"] == "S"
    assert request["messages"] == [{"role": "user", "content": "Q"}]
    assert request["tool_choice"] == {"type": "auto"}
    assert [t["name"] for t in request["tools"]] == [
        "search_memories",
        "list_memories",
        "get_memory",
    ]
    assert request["tools"][0]["input_schema"]["required"] == ["query"]
    assert "output_config" not in request
    assert request["fallbacks"] == "default"
    assert request["betas"] == [claude.FALLBACK_BETA]


def test_final_turn_keeps_the_tools_but_forbids_calls_and_demands_json(sdk):
    sdk.replies = [response(text('{"answer": "x", "memory_ids": []}'))]

    reply = ClaudeClient().chat(
        "claude-haiku-5-5",
        [{"role": "user", "content": "Q"}],
        response_format=ANSWER_SCHEMA,
    )

    assert reply == {"role": "assistant", "content": '{"answer": "x", "memory_ids": []}'}
    request = sdk.requests[0]
    assert len(request["tools"]) == 3
    assert request["tool_choice"] == {"type": "none"}
    schema = request["output_config"]["format"]["schema"]
    assert request["output_config"]["format"]["type"] == "json_schema"
    assert schema == {**ANSWER_SCHEMA, "additionalProperties": False}
    assert "fallbacks" not in request  # Haiku does not take the parameter


def test_ask_runs_end_to_end_through_the_claude_client(sdk, db, make_memory):
    beach = make_memory(title="Beach day", notes="sand waves ocean")
    db.upsert_memory(beach)
    sdk.replies = [
        response(tool_use("t1", "search_memories", query="ocean"), stop_reason="tool_use"),
        response(text(final("You went to the beach.", [beach.id])["content"])),
    ]

    result = ask("Beach?", db, ClaudeClient(), chat_model="m", embed_model=None)

    assert result.answer == "You went to the beach."
    assert result.memories == [beach]
    # The second request carried the search result back under the call's id.
    results = sdk.requests[1]["messages"][-1]["content"]
    assert results[0]["tool_use_id"] == "t1"
    assert beach.id in results[0]["content"]


def test_list_models(sdk):
    sdk.models = [SimpleNamespace(id="claude-opus-5-5"), SimpleNamespace(id="b")]
    assert ClaudeClient().list_models() == [{"name": "claude-opus-5-5"}, {"name": "b"}]


def test_without_a_saved_key_the_sdk_finds_the_sign_in(sdk):
    save_key("")
    sdk.credentials = object()
    sdk.replies = [response(text("hi"))]

    reply = ClaudeClient().chat("m", [{"role": "user", "content": "Q"}])

    assert reply["content"] == "hi"
    assert sdk.init == [{"api_key": None, "timeout": 180.0}]


def test_no_key_and_no_sign_in_is_reported_before_any_request(temp_storage, monkeypatch):
    # The real SDK, so its own credential lookup is what gets checked. It
    # looks for a sign-in under APPDATA, or under the home folder elsewhere.
    for name in [n for n in os.environ if n.startswith("ANTHROPIC_")]:
        monkeypatch.delenv(name)
    for name in ("APPDATA", "USERPROFILE", "HOME"):
        monkeypatch.setenv(name, str(temp_storage))
    with pytest.raises(ClaudeError, match="Add your Anthropic API key"):
        ClaudeClient().chat("m", [{"role": "user", "content": "Q"}])

    monkeypatch.setenv("ANTHROPIC_API_KEY", "from-env")
    assert ClaudeClient()._call(lambda client: client.api_key) == "from-env"


def _status(cls, code: int):
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    body = {"error": {"message": "credit balance too low"}}
    return cls("boom", response=httpx2.Response(code, request=request), body=body)


_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (_status(anthropic.AuthenticationError, 401), "did not accept that API key"),
        (_status(anthropic.NotFoundError, 404), "model is not available"),
        (_status(anthropic.RateLimitError, 429), "limiting requests"),
        (_status(anthropic.BadRequestError, 400), "Claude returned an error:"),
        (anthropic.APITimeoutError(request=_REQUEST), "took too long"),
        (anthropic.APIConnectionError(request=_REQUEST), "Could not reach Anthropic"),
        (anthropic.CredentialsError("unreadable"), "sign-in on this computer"),
        (anthropic.WorkloadIdentityError("expired"), "sign-in on this computer"),
    ],
)
def test_sdk_failures_become_messages_for_the_user(sdk, failure, expected):
    sdk.replies = [failure]
    with pytest.raises(ClaudeError, match=expected):
        ClaudeClient().chat("m", [{"role": "user", "content": "Q"}])


def test_a_rejected_sign_in_is_not_blamed_on_a_key(sdk):
    save_key("")
    sdk.credentials = object()
    sdk.replies = [_status(anthropic.AuthenticationError, 401)]
    with pytest.raises(ClaudeError, match="sign-in on this computer"):
        ClaudeClient().chat("m", [{"role": "user", "content": "Q"}])


def test_refusal_is_reported_not_parsed(sdk):
    sdk.replies = [response(stop_reason="refusal")]
    with pytest.raises(ClaudeError, match="declined"):
        ClaudeClient().chat("m", [{"role": "user", "content": "Q"}])
