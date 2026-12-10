"""Ask your memories: a question box answered by a local model (Ollama) or,
if the user opts in, by Claude, with sources."""

from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import Callable

import flet as ft

from ..ai.ask import AskResult, ask
from ..ai.claude import (
    DEFAULT_CLAUDE_MODEL,
    ClaudeClient,
    ClaudeError,
    sign_in,
    sign_out,
    signed_in,
)
from ..ai.client import (
    DEFAULT_CHAT_MODEL,
    DEFAULT_EMBED_MODEL,
    AIError,
    LLMClient,
    ModelMissing,
    OllamaClient,
    OllamaTimeout,
    OllamaUnavailable,
)
from ..models import Memory
from ..state import AppState
from ..storage import Database
from ..theme import accent, highlight

NO_MEMORIES = "Add a memory first. There is nothing to search yet."
CHAT_SETTING = "ai_chat_model"
EMBED_SETTING = "ai_embed_model"
PROVIDER_SETTING = "ai_provider"  # "ollama" (default) or "claude"
CLAUDE_SETTING = "ai_claude_model"

OLLAMA_HINT = (
    "Models you have pulled with Ollama. Changing the search model "
    "re-indexes your memories on the next question."
)
CLAUDE_HINT = (
    "Sign in with an Anthropic Console account (platform.claude.com). Each "
    "question is billed to that account's API credits. The sign-in stays on "
    "this computer and out of backups."
)
SIGN_IN = "Sign in with Anthropic"
SIGN_OUT = "Sign out of Anthropic"
SIGNING_IN = (
    "Approve the sign-in in the browser tab that just opened. Time Capsule "
    "waits up to five minutes."
)
OLLAMA_PRIVACY = "Answered on this computer by Ollama. Nothing leaves your machine."
CLAUDE_PRIVACY = (
    "Answered by Claude. Your question and the memories it looks up are "
    "sent to Anthropic."
)


def model_choices(installed: list[dict], capability: str, current: str) -> list[str]:
    """Names of installed models that have the capability, plus the current one."""
    names = {
        m["name"].removesuffix(":latest")
        for m in installed
        # Older Ollama versions do not report capabilities: offer every model.
        if capability in m.get("capabilities", [capability])
    }
    return sorted(names | {current})


def error_message(exc: Exception) -> str:
    """What to tell the user when a question could not be answered."""
    if isinstance(exc, ClaudeError):
        return str(exc)
    if isinstance(exc, ModelMissing):
        return (
            f"The model “{exc.model}” is not installed. Run this in a terminal, "
            f"then ask again:\n\nollama pull {exc.model}"
        )
    if isinstance(exc, OllamaUnavailable):
        return (
            "Ollama isn't running. Start it (or install it from ollama.com), "
            "then ask again. Or answer with Claude instead: pick it in the "
            "model settings (the sliders button)."
        )
    if isinstance(exc, OllamaTimeout):
        return (
            "Ollama took too long to answer. The first question after it "
            "starts is the slowest, so try again."
        )
    return "Something went wrong while asking the model. Try again."


class AskDialog:
    """Question in, short answer out, with the memories it came from."""

    def __init__(
        self,
        page: ft.Page,
        state: AppState,
        on_open: Callable[[Memory], None],
        client: LLMClient | None = None,
    ) -> None:
        self.page = page
        self.state = state
        self.on_open = on_open
        self._injected = client  # tests; otherwise chosen by provider

        self.question = ft.TextField(
            label="Your question",
            hint_text="When did we go to the beach?",
            autofocus=True,
            expand=True,
            on_submit=self._ask,
        )
        self.ask_button = ft.FilledButton("Ask", on_click=self._ask)
        self.chat_dd = ft.Dropdown(
            label="Chat model",
            expand=True,
            on_select=lambda e: self.state.set_setting(
                CLAUDE_SETTING if self._claude() else CHAT_SETTING, e.control.value
            ),
        )
        self.provider_dd = ft.Dropdown(
            label="Answer with",
            expand=True,
            options=[
                ft.dropdown.Option(key="ollama", text="Ollama (on this computer)"),
                ft.dropdown.Option(key="claude", text="Claude (Anthropic, online)"),
            ],
            on_select=self._set_provider,
        )
        self.sign_in_button = ft.OutlinedButton(SIGN_IN, on_click=self._sign_in_or_out)
        self.models_hint = ft.Text("", size=11, color=ft.Colors.ON_SURFACE_VARIANT)
        self.privacy = ft.Text(
            CLAUDE_PRIVACY if self._claude() else OLLAMA_PRIVACY,
            size=11,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        self.embed_dd = ft.Dropdown(
            label="Search model",
            expand=True,
            on_select=lambda e: self.state.set_setting(EMBED_SETTING, e.control.value),
        )
        self.models = ft.Column(
            [
                ft.Row([self.provider_dd]),
                self.sign_in_button,
                ft.Row([self.chat_dd, self.embed_dd], spacing=10),
                self.models_hint,
            ],
            spacing=6,
            visible=False,
        )
        self.progress = ft.ProgressBar(visible=False)
        self.answer = ft.Text("", selectable=True)
        self.timing = ft.Text("", size=11, color=ft.Colors.ON_SURFACE_VARIANT)
        self.cards = ft.Column(spacing=6)

        self.dialog = ft.AlertDialog(
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.AUTO_AWESOME, color=highlight()),
                    ft.Text("Ask your memories"),
                ],
                spacing=8,
            ),
            content=ft.Container(
                width=480,
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                self.question,
                                self.ask_button,
                                ft.IconButton(
                                    icon=ft.Icons.TUNE,
                                    tooltip="Choose models",
                                    on_click=self._toggle_models,
                                ),
                            ],
                            spacing=10,
                        ),
                        self.models,
                        self.progress,
                        self.answer,
                        self.cards,
                        self.timing,
                        self.privacy,
                    ],
                    tight=True,
                    spacing=12,
                    scroll=ft.ScrollMode.AUTO,
                ),
            ),
            actions=[ft.TextButton("Close", on_click=lambda _: self.page.pop_dialog())],
        )

    def open(self) -> None:
        self.page.show_dialog(self.dialog)

    async def _ask(self, _=None) -> None:
        question = (self.question.value or "").strip()
        if not question or self.ask_button.disabled:
            return
        if not self.state.memories:
            self._show(NO_MEMORIES)
            return
        self._set_busy(True)
        try:
            result = await asyncio.to_thread(self._answer, question)
        except AIError as exc:
            self._show(error_message(exc))
        except sqlite3.Error:
            self._show("Could not read your memories. Try again.")
        else:
            self._show_result(result)
        finally:
            self._set_busy(False)

    def _claude(self) -> bool:
        return self.state.settings.get(PROVIDER_SETTING) == "claude"

    def _client(self) -> LLMClient:
        return self._injected or (ClaudeClient() if self._claude() else OllamaClient())

    def _models(self) -> tuple[str, str | None]:
        """(chat model, search model); Claude has no search model."""
        settings = self.state.settings
        if self._claude():
            return settings.get(CLAUDE_SETTING, DEFAULT_CLAUDE_MODEL), None
        return (
            settings.get(CHAT_SETTING, DEFAULT_CHAT_MODEL),
            settings.get(EMBED_SETTING, DEFAULT_EMBED_MODEL),
        )

    async def _toggle_models(self, _=None) -> None:
        """Show or hide the model settings."""
        if self.models.visible:
            self.models.visible = False
            self.page.update()
            return
        await self._fill_models()

    async def _set_provider(self, e) -> None:
        self.state.set_setting(PROVIDER_SETTING, e.control.value)
        self.privacy.value = CLAUDE_PRIVACY if self._claude() else OLLAMA_PRIVACY
        self._show("")
        await self._fill_models()

    async def _sign_in_or_out(self, _=None) -> None:
        if self.sign_in_button.disabled:
            return
        signing_in = not signed_in()
        self.sign_in_button.disabled = True
        self._show(SIGNING_IN if signing_in else "")
        problem = ""
        try:
            # Signing in blocks until the user approves in the browser.
            await asyncio.to_thread(sign_in if signing_in else sign_out)
        except ClaudeError as exc:
            problem = str(exc)
        finally:
            self.sign_in_button.disabled = False
        self._show("")
        await self._fill_models()  # relabels the button, reloads the model list
        if problem:
            self._show(problem)

    async def _fill_models(self) -> None:
        """Show the model settings, filled from what the provider offers."""
        claude = self._claude()
        try:
            installed = await asyncio.to_thread(self._client().list_models)
        except AIError as exc:
            # Still open the settings: the fix may be signing in or another provider.
            self._show(error_message(exc))
            installed = []
        chat, embed = self._models()
        for dropdown, capability, current in (
            (self.chat_dd, "tools", chat),
            (self.embed_dd, "embedding", embed),
        ):
            dropdown.visible = current is not None
            dropdown.options = [
                ft.dropdown.Option(key=name, text=name)
                for name in model_choices(installed, capability, current or "")
            ]
            dropdown.value = current
        self.provider_dd.value = "claude" if claude else "ollama"
        self.sign_in_button.visible = claude
        self.sign_in_button.content = SIGN_OUT if claude and signed_in() else SIGN_IN
        self.models_hint.value = CLAUDE_HINT if claude else OLLAMA_HINT
        self.models.visible = True
        self.page.update()

    def _answer(self, question: str) -> AskResult:
        """Worker thread: SQLite connections are per thread, so open our own."""
        chat_model, embed_model = self._models()
        db = Database(self.state.db.path)
        try:
            return ask(
                question,
                db,
                self._client(),
                chat_model=chat_model,
                embed_model=embed_model,
            )
        finally:
            db.close()

    def _set_busy(self, busy: bool) -> None:
        self.ask_button.disabled = busy
        self.progress.visible = busy
        self.page.update()

    def _show(self, text: str, cards: list[ft.Control] | None = None) -> None:
        self.answer.value = text
        self.cards.controls = cards or []
        self.timing.value = ""
        self.page.update()

    def _show_result(self, result: AskResult) -> None:
        # Cite the app's own Memory objects so opening one edits the real thing.
        by_id = {m.id: m for m in self.state.memories}
        cited = [by_id[m.id] for m in result.memories if m.id in by_id]
        self._show(result.answer, [self._card(m) for m in cited])
        rounds = result.tool_rounds
        self.timing.value = (
            f"{result.seconds:.1f} s · {rounds} tool round{'' if rounds == 1 else 's'}"
        )
        self.page.update()

    def _card(self, memory: Memory) -> ft.Control:
        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.FAVORITE, color=accent(), size=20),
                    ft.Column(
                        [
                            ft.Text(memory.title, weight=ft.FontWeight.BOLD),
                            ft.Text(memory.day.strftime("%B %d, %Y"), size=12),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18),
                ],
                spacing=12,
            ),
            ink=True,
            border_radius=10,
            padding=8,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            tooltip="Open this memory",
            on_click=lambda _, m=memory: self._open(m),
        )

    def _open(self, memory: Memory) -> None:
        self.page.pop_dialog()
        self.on_open(memory)
