"""Claude (Anthropic API) as the chat model, for people without Ollama.

The only credential is a sign-in to an Anthropic Console account, made from
the app. API keys are not read: not a saved one, not ANTHROPIC_API_KEY.

Implements LLMClient by translating the Ollama-style messages the ask loop
builds into Anthropic's format and back. There is no embed(): Anthropic has
no embedding model, so ask() is called with embed_model=None.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from typing import Any

from .. import storage
from .client import CHAT_TIMEOUT, AIError
from .tools import TOOL_SPECS

DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
# The Console sign-in made with "Sign in with Anthropic" lives in this folder
# beside the database, not in it: settings go into backups. It is the app's
# own: %APPDATA%\Anthropic, which other Anthropic tools share, is never used.
SIGN_IN_DIR = "anthropic"
# ant gives up by itself after five minutes; this only stops a hung process.
SIGN_IN_TIMEOUT = 330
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

NOT_SIGNED_IN = (
    "Sign in to Anthropic first: open the model settings (the sliders button) "
    "and click Sign in with Anthropic."
)
BAD_SIGN_IN = (
    "Your Anthropic sign-in could not be used. Sign in again in the model "
    "settings (the sliders button)."
)
NO_ANT = (
    "Signing in needs the installed version of Time Capsule, which includes "
    "Anthropic's sign-in tool. The portable copy does not have it."
)


class ClaudeError(AIError):
    """A failure whose message is already written for the user."""


def _sign_in_dir() -> str:
    return os.path.join(storage.APP_DIR, SIGN_IN_DIR)


def _ant() -> str | None:
    """Anthropic's ant CLI: the one the installer puts beside the app, or one
    on PATH (the portable copy, or running from source)."""
    beside = os.path.join(os.path.dirname(sys.executable), "ant", "ant.exe")
    return beside if os.path.exists(beside) else shutil.which("ant")


def _run_ant(command: str) -> None:
    """Run ``ant auth <command>`` against the app's own sign-in folder."""
    ant = _ant()
    if not ant:
        raise ClaudeError(NO_ANT)
    # Nothing inherited may point ant at another tool's key, profile or folder.
    env = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC_")}
    env["ANTHROPIC_CONFIG_DIR"] = _sign_in_dir()
    try:
        done = subprocess.run(
            [ant, "auth", command],
            env=env,
            # No console: without this ant would wait for a code to be pasted.
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=SIGN_IN_TIMEOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ClaudeError("Signing in did not finish. Try again.") from exc
    if done.returncode:
        lines = done.stderr.strip().splitlines() or ["no reason given"]
        reason = lines[-1].removeprefix("Code: ")
        raise ClaudeError(f"Signing in did not finish ({reason}). Try again.")


def sign_in() -> None:
    """Sign in to an Anthropic Console account. The SDK can use and renew a
    sign-in but cannot start one, so this runs ``ant auth login``: it opens
    the browser and blocks until the user approves there (up to five minutes).

    shortcut: the wait cannot be cancelled; add a Cancel button that stops
    the process if people ask for one.
    """
    _run_ant("login")


def sign_out() -> None:
    """Revoke the sign-in where possible, and always remove it from here."""
    try:
        _run_ant("logout")
    except ClaudeError:
        pass  # offline, or no ant: the copy on this computer still goes
    shutil.rmtree(_sign_in_dir(), ignore_errors=True)


def sign_in_config() -> dict[str, Any] | None:
    """The app's own sign-in, as ``anthropic.Anthropic(config=...)`` takes it,
    or None when nobody has signed in."""
    folder = _sign_in_dir()
    try:
        with open(os.path.join(folder, "configs", "default.json"), encoding="utf-8") as fh:
            config = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(config, dict):
        return None
    auth = config.get("authentication")
    if isinstance(auth, dict):
        # The SDK looks under its default folder unless told where the tokens are.
        auth.setdefault(
            "credentials_path", os.path.join(folder, "credentials", "default.json")
        )
    return config


def signed_in() -> bool:
    return sign_in_config() is not None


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
    def __init__(self) -> None:
        # Running totals over every chat() call; the evals report them.
        self.input_tokens = 0
        self.output_tokens = 0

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
        # Counted before the refusal check: a refused request is billed too.
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens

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

        config = sign_in_config()
        if not config:
            raise ClaudeError(NOT_SIGNED_IN)
        try:
            # config= is the only credential: with it the SDK does not look at
            # ANTHROPIC_API_KEY or at a sign-in another tool has made.
            return request(anthropic.Anthropic(config=config, timeout=CHAT_TIMEOUT))
        except anthropic.AuthenticationError as exc:
            raise ClaudeError(BAD_SIGN_IN) from exc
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
        # A sign-in whose files are damaged, or whose renewal was refused.
        except (anthropic.CredentialsError, anthropic.WorkloadIdentityError) as exc:
            raise ClaudeError(BAD_SIGN_IN) from exc
