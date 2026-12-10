"""Claude (Anthropic API) as the chat model, for people without Ollama.

Implements LLMClient by translating the Ollama-style messages the ask loop
builds into Anthropic's format and back. There is no embed(): Anthropic has
no embedding model, so ask() is called with embed_model=None.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from .. import storage
from .client import CHAT_TIMEOUT, AIError
from .tools import TOOL_SPECS

DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
KEY_NAME = "anthropic_key.txt"
MAX_TOKENS = 16000
# A request the safety classifiers decline is re-run on another Claude model
# by the API itself. Only these model families accept the parameter.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = (
    "claude-fable-5-2",
    "claude-fable-5-1",
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-sonnet-5-5",
)

NO_KEY = (
    "Add your Anthropic API key first: open the model settings (the sliders "
    "button) and paste it in. You can create one at platform.claude.com."
)
BAD_SIGN_IN = (
    "The Anthropic sign-in on this computer could not be used. Run ant auth "
    "login in a terminal again, or paste an API key in the model settings "
    "(the sliders button)."
)


class ClaudeError(AIError):
    """A failure whose message is already written for the user."""


def _key_file() -> str:
    return os.path.join(storage.APP_DIR, KEY_NAME)


def load_key() -> str:
    """The saved API key, or "" if there is none."""
    try:
        with open(_key_file(), encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def save_key(key: str) -> None:
    """Keep the key beside the database, not in it: settings go into backups.

    shortcut: plain text in the user's profile; move to Windows Credential
    Manager if the app is ever used on shared accounts.
    """
    os.makedirs(storage.APP_DIR, exist_ok=True)
    with open(_key_file(), "w", encoding="utf-8") as fh:
        fh.write(key.strip())


def _tools(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "name": spec["function"]["name"],
            "description": spec["function"]["description"],
            "input_schema": spec["function"]["parameters"],
        }
        for spec in specs
    ]


def _convert(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Ollama-style history -> (system prompt, Anthropic messages)."""
    system = ""
    out: list[dict[str, Any]] = []
    call_ids: list[str] = []  # the last assistant turn's tool calls, in order
    for message in messages:
        role, content = message["role"], message.get("content") or ""
        if role == "system":
            system = content
        elif role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": call_ids.pop(0),
                "content": content,
            }
            # Every result of one turn must go back in a single user message.
            if out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        elif role == "assistant":
            calls = message.get("tool_calls") or []
            call_ids = [call["id"] for call in calls]
            blocks: list[dict[str, Any]] = []
            if content or not calls:  # an assistant turn may not be empty
                blocks.append({"type": "text", "text": content or "(no reply)"})
            blocks += [
                {
                    "type": "tool_use",
                    "id": call["id"],
                    "name": call["function"]["name"],
                    "input": call["function"]["arguments"],
                }
                for call in calls
            ]
            out.append({"role": "assistant", "content": blocks})
        else:
            out.append({"role": "user", "content": content})
    return system, out


class ClaudeClient:
    def list_models(self) -> list[dict[str, Any]]:
        # list() inside the call: later pages are fetched while iterating.
        return [{"name": m.id} for m in self._call(lambda c: list(c.models.list()))]

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        raise AIError("Claude has no embedding model")

    def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        system, history = _convert(messages)
        request: dict[str, Any] = {
            "model": model,
            "max_tokens": MAX_TOKENS,
            "system": system,
            "messages": history,
            # A history that holds tool calls is rejected without the tool
            # list, so "no tools this turn" is said with tool_choice instead.
            "tools": _tools(tools or TOOL_SPECS),
            "tool_choice": {"type": "auto" if tools else "none"},
        }
        if response_format:
            request["output_config"] = {
                "format": {
                    "type": "json_schema",
                    "schema": {**response_format, "additionalProperties": False},
                }
            }
        if model.startswith(FALLBACK_MODELS):
            request.update(betas=[FALLBACK_BETA], fallbacks="default")
        response = self._call(lambda c: c.beta.messages.create(**request))

        if response.stop_reason == "refusal":
            raise ClaudeError("Claude declined to answer that question.")
        # shortcut: thinking blocks are not kept, so reasoning is not carried
        # between tool rounds. Replaying them needs an unchanged request prefix
        # (same tools, untouched history); do that if answers seem forgetful.
        reply: dict[str, Any] = {
            "role": "assistant",
            "content": "".join(b.text for b in response.content if b.type == "text"),
        }
        calls = [
            {"id": b.id, "function": {"name": b.name, "arguments": b.input}}
            for b in response.content
            if b.type == "tool_use"
        ]
        if calls:
            reply["tool_calls"] = calls
        return reply

    def _call(self, request: Callable[[Any], Any]) -> Any:
        """Run one SDK request, turning its failures into messages for the user."""
        # Imported here so the app starts, and Ollama works, without the package.
        import anthropic

        key = load_key()
        try:
            # Without a saved key the SDK looks for a credential itself:
            # ANTHROPIC_API_KEY, then a sign-in made with `ant auth login`.
            client = anthropic.Anthropic(api_key=key or None, timeout=CHAT_TIMEOUT)
            if not (client.api_key or client.auth_token or client.credentials):
                raise ClaudeError(NO_KEY)
            return request(client)
        except anthropic.AuthenticationError as exc:
            if not key:
                raise ClaudeError(BAD_SIGN_IN) from exc
            raise ClaudeError(
                "Anthropic did not accept that API key. Check it in the model "
                "settings and ask again."
            ) from exc
        except anthropic.NotFoundError as exc:
            raise ClaudeError(
                "That Claude model is not available to your account. Pick "
                "another one in the model settings."
            ) from exc
        except anthropic.RateLimitError as exc:
            raise ClaudeError(
                "Anthropic is limiting requests for your account right now. "
                "Wait a minute and ask again."
            ) from exc
        except anthropic.APIStatusError as exc:
            raise ClaudeError(f"Claude returned an error: {exc.message}") from exc
        except anthropic.APITimeoutError as exc:  # before its parent class
            raise ClaudeError("Claude took too long to answer. Ask again.") from exc
        except anthropic.APIConnectionError as exc:
            raise ClaudeError(
                "Could not reach Anthropic. Check your internet connection and "
                "ask again."
            ) from exc
        # A sign-in whose files are broken, or whose renewal was refused.
        except (anthropic.CredentialsError, anthropic.WorkloadIdentityError) as exc:
            raise ClaudeError(BAD_SIGN_IN) from exc
