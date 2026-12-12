"""What's new: the release notes, shown once after the app updates."""

from __future__ import annotations

import flet as ft

from .. import APP_NAME
from ..theme import alert_dialog


class WhatsNewDialog:
    """Shows one version's changelog entry; long notes scroll."""

    def __init__(self, page: ft.Page, version: str, notes: str) -> None:
        self.page = page
        self.dialog = alert_dialog(
            title=ft.Text(f"What's new in {APP_NAME} {version}"),
            # A phone's dialog clamps this width to the screen.
            content=ft.Container(
                width=480,
                content=ft.Markdown(
                    notes, extension_set=ft.MarkdownExtensionSet.GITHUB_WEB
                ),
            ),
            scrollable=True,
            actions=[ft.FilledButton("Got it", on_click=lambda _: page.pop_dialog())],
        )

    def open(self) -> None:
        self.page.show_dialog(self.dialog)
