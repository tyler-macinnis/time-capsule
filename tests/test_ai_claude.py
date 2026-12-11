"""Claude client: sign-in, message translation, request shape, and error
mapping, with the Anthropic SDK client stubbed out (no network, no account)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from fakes import final, tool_call

from timecapsule.ai import claude
from timecapsule.ai.ask import ANSWER_SCHEMA, ask
from timecapsule.ai.claude import ClaudeClient, ClaudeError
from timecapsule.ai.tools import TOOL_SPECS


def text(value: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=value)


def tool_use(id: str, name: str, **input) -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", id=id, name=name, input=input)


def response(
    *blocks, stop_reason: str = "end_turn", tokens: tuple[int, int] = (1, 1)
) -> SimpleNamespace:
    return SimpleNamespace(
        content=list(blocks),
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1]),
    )


def _signed_in(app_dir) -> None:
    """A sign-in on disk, in the shape `ant auth login` and the SDK share."""
    folder = app_dir / "anthropic"
    (folder / "configs").mkdir(parents=True)
    (folder / "credentials").mkdir()
    (folder / "configs" / "default.json").write_text(
        json.dumps(
            {
                "authentication": {"type": "user_oauth", "client_id": "c"},
                "workspace_id": "wrkspc_1",
            }
        )
    )
    (folder / "credentials" / "default.json").write_text(
        json.dumps({"access_token": "t", "refresh_token": "r", "expires_at": 4102444800})
    )


@pytest.fixture
def sdk(monkeypatch, temp_storage):
    """Sign in, and replace anthropic.Anthropic; returns the stub, which records
    requests and answers them from ``replies`` (an exception is raised instead)."""
    stub = SimpleNamespace(requests=[], replies=[], init=[], models=[])

    def create(**request):
        stub.requests.append(request)
        reply = stub.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def client(**kwargs):
        stub.init.append(kwargs)
        return SimpleNamespace(
            beta=SimpleNamespace(messages=SimpleNamespace(create=create)),
            models=SimpleNamespace(list=lambda: iter(stub.models)),
        )

    monkeypatch.setattr(anthropic, "Anthropic", client)
    _signed_in(temp_storage)
    return stub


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
    assert sdk.init == [{"config": claude.sign_in_config(), "timeout": 180.0}]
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


def test_chat_keeps_running_totals_of_tokens_used(sdk):
    sdk.replies = [
        response(tool_use("t1", "search_memories", query="x"), tokens=(1200, 40)),
        # Billed even though it is refused, so it still counts.
        response(stop_reason="refusal", tokens=(1500, 7)),
    ]
    client = ClaudeClient()
    assert (client.input_tokens, client.output_tokens) == (0, 0)

    client.chat("m", [{"role": "user", "content": "Q"}], tools=TOOL_SPECS)
    with pytest.raises(ClaudeError):
        client.chat("m", [{"role": "user", "content": "Q"}])

    assert (client.input_tokens, client.output_tokens) == (2700, 47)


def test_list_models(sdk):
    sdk.models = [SimpleNamespace(id="claude-opus-5-5"), SimpleNamespace(id="b")]
    assert ClaudeClient().list_models() == [{"name": "claude-opus-5-5"}, {"name": "b"}]


def test_without_a_sign_in_nothing_is_sent_even_with_a_key_around(
    sdk, temp_storage, monkeypatch
):
    shutil.rmtree(temp_storage / "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-be-used")
    (temp_storage / "anthropic_key.txt").write_text("saved by an earlier version")

    with pytest.raises(ClaudeError, match="Sign in to Anthropic first"):
        ClaudeClient().chat("m", [{"role": "user", "content": "Q"}])
    assert sdk.init == []


def _status(cls, code: int):
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    body = {"error": {"message": "credit balance too low"}}
    return cls("boom", response=httpx2.Response(code, request=request), body=body)


_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (_status(anthropic.AuthenticationError, 401), "sign-in could not be used"),
        (_status(anthropic.NotFoundError, 404), "model is not available"),
        (_status(anthropic.RateLimitError, 429), "limiting requests"),
        (_status(anthropic.BadRequestError, 400), "Claude returned an error:"),
        (anthropic.APITimeoutError(request=_REQUEST), "took too long"),
        (anthropic.APIConnectionError(request=_REQUEST), "Could not reach Anthropic"),
        (anthropic.CredentialsError("unreadable"), "sign-in could not be used"),
        (anthropic.WorkloadIdentityError("expired"), "sign-in could not be used"),
    ],
)
def test_sdk_failures_become_messages_for_the_user(sdk, failure, expected):
    sdk.replies = [failure]
    with pytest.raises(ClaudeError, match=expected):
        ClaudeClient().chat("m", [{"role": "user", "content": "Q"}])


def test_refusal_is_reported_not_parsed(sdk):
    sdk.replies = [response(stop_reason="refusal")]
    with pytest.raises(ClaudeError, match="declined"):
        ClaudeClient().chat("m", [{"role": "user", "content": "Q"}])


@pytest.fixture
def ant(monkeypatch):
    """Stand in for the ant CLI: records each run and answers with ``result``."""
    stub = SimpleNamespace(runs=[], result=SimpleNamespace(returncode=0, stderr=""))

    def run(args, **kwargs):
        stub.runs.append((args, kwargs))
        return stub.result

    monkeypatch.setattr(claude, "_ant", lambda: "ant.exe")
    monkeypatch.setattr(claude.subprocess, "run", run)
    return stub


def test_sign_in_runs_ant_in_the_apps_own_folder(ant, temp_storage, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_PROFILE", "someone-elses")
    claude.sign_in()

    ((args, kwargs),) = ant.runs
    assert args == ["ant.exe", "auth", "login"]
    assert kwargs["env"]["ANTHROPIC_CONFIG_DIR"] == str(temp_storage / "anthropic")
    # Nothing inherited may point ant at another tool's sign-in.
    assert "ANTHROPIC_PROFILE" not in kwargs["env"]
    # The app has no console, so ant must not wait for a pasted code.
    assert kwargs["stdin"] == subprocess.DEVNULL


def test_a_sign_in_that_fails_says_why(ant):
    ant.result = SimpleNamespace(
        returncode=1,
        stderr="Waiting for authentication...\nCode: timed out waiting for authorization\n",
    )
    with pytest.raises(ClaudeError, match=r"\(timed out waiting for authorization\)"):
        claude.sign_in()


def test_sign_in_without_the_ant_tool_points_at_the_installed_version(monkeypatch):
    monkeypatch.setattr(claude, "_ant", lambda: None)
    with pytest.raises(ClaudeError, match="installed version"):
        claude.sign_in()


def test_a_saved_sign_in_is_handed_to_the_sdk(temp_storage, monkeypatch):
    # The real SDK, reading a sign-in from the app's own folder.
    for name in [n for n in os.environ if n.startswith("ANTHROPIC_")]:
        monkeypatch.delenv(name)
    assert not claude.signed_in()
    _signed_in(temp_storage)
    assert claude.signed_in()

    client = ClaudeClient()._call(lambda c: c)
    assert client.api_key is None
    assert client.credentials is not None
    assert client.default_headers["anthropic-workspace-id"] == "wrkspc_1"


def test_sign_out_revokes_with_ant_and_removes_the_sign_in(ant, temp_storage):
    _signed_in(temp_storage)
    claude.sign_out()

    assert ant.runs[0][0] == ["ant.exe", "auth", "logout"]
    assert not (temp_storage / "anthropic").exists()


def test_sign_out_removes_the_sign_in_even_when_ant_cannot_revoke_it(temp_storage, monkeypatch):
    _signed_in(temp_storage)
    monkeypatch.setattr(claude, "_ant", lambda: None)
    claude.sign_out()

    assert not claude.signed_in()
