"""Ask your memories: a question box answered by a local model, with sources."""

from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import Callable

import flet as ft

from ..ai.ask import AskResult, ask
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
    if isinstance(exc, ModelMissing):
        return (
            f"The model “{exc.model}” is not installed. Run this in a terminal, "
            f"then ask again:\n\nollama pull {exc.model}"
        )
    if isinstance(exc, OllamaUnavailable):
        return (
            "Ollama isn't running. Start it (or install it from ollama.com), "
            "then ask again."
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
        self.client = client or OllamaClient()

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
            on_select=lambda e: self.state.set_setting(CHAT_SETTING, e.control.value),
        )
        self.embed_dd = ft.Dropdown(
            label="Search model",
            expand=True,
            on_select=lambda e: self.state.set_setting(EMBED_SETTING, e.control.value),
        )
        self.models = ft.Column(
            [
                ft.Row([self.chat_dd, self.embed_dd], spacing=10),
                ft.Text(
                    "Models you have pulled with Ollama. Changing the search "
                    "model re-indexes your memories on the next question.",
                    size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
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
                        ft.Text(
                            "Answered on this computer by Ollama. "
                            "Nothing leaves your machine.",
                            size=11,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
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

    async def _toggle_models(self, _=None) -> None:
        """Show or hide the model pickers, filled from what Ollama has installed."""
        if self.models.visible:
            self.models.visible = False
            self.page.update()
            return
        try:
            installed = await asyncio.to_thread(self.client.list_models)
        except AIError as exc:
            self._show(error_message(exc))
            return
        settings = self.state.settings
        for dropdown, capability, current in (
            (self.chat_dd, "tools", settings.get(CHAT_SETTING, DEFAULT_CHAT_MODEL)),
            (
                self.embed_dd,
                "embedding",
                settings.get(EMBED_SETTING, DEFAULT_EMBED_MODEL),
            ),
        ):
            dropdown.options = [
                ft.dropdown.Option(key=name, text=name)
                for name in model_choices(installed, capability, current)
            ]
            dropdown.value = current
        self.models.visible = True
        self.page.update()

    def _answer(self, question: str) -> AskResult:
        """Worker thread: SQLite connections are per thread, so open our own."""
        settings = self.state.settings
        db = Database(self.state.db.path)
        try:
            return ask(
                question,
                db,
                self.client,
                chat_model=settings.get(CHAT_SETTING, DEFAULT_CHAT_MODEL),
                embed_model=settings.get(EMBED_SETTING, DEFAULT_EMBED_MODEL),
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
