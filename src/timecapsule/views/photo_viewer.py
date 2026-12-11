"""A full-window photo viewer that steps through a list of photos."""

from __future__ import annotations

import os
from collections.abc import Callable

import flet as ft

from .. import storage
from ..models import Memory
from ..utils import time_since

_WHITE = ft.Colors.WHITE
_MUTED = ft.Colors.with_opacity(0.7, ft.Colors.WHITE)


def _placeholder() -> ft.Control:
    return ft.Column(
        [
            ft.Icon(ft.Icons.BROKEN_IMAGE_OUTLINED, size=64, color=_MUTED),
            ft.Text("Photo not found", color=_MUTED),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        alignment=ft.MainAxisAlignment.CENTER,
        tight=True,
    )


class PhotoViewer:
    """Show photos[index] full size; previous/next wrap around the ends."""

    def __init__(
        self,
        page: ft.Page,
        photos: list[tuple[str, Memory]],
        index: int,
        on_open_memory: Callable[[Memory], None],
    ) -> None:
        self.page = page
        self.photos = photos
        self.index = index
        self.on_open_memory = on_open_memory
        self._prev_key_handler = None

        self.frame = ft.Container(expand=True, alignment=ft.Alignment.CENTER)
        self.title = ft.Text(
            weight=ft.FontWeight.BOLD,
            color=_WHITE,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self.subtitle = ft.Text(size=12, color=_MUTED)
        several = len(photos) > 1
        prev = ft.IconButton(
            icon=ft.Icons.CHEVRON_LEFT,
            icon_color=_WHITE,
            icon_size=32,
            tooltip="Previous photo",
            visible=several,
            on_click=lambda _: self._step(-1),
        )
        nxt = ft.IconButton(
            icon=ft.Icons.CHEVRON_RIGHT,
            icon_color=_WHITE,
            icon_size=32,
            tooltip="Next photo",
            visible=several,
            on_click=lambda _: self._step(1),
        )
        caption = ft.Column(
            [self.title, self.subtitle],
            spacing=2,
            tight=True,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        tools = ft.Row(
            [
                ft.IconButton(
                    icon=ft.Icons.EDIT_OUTLINED,
                    icon_color=_WHITE,
                    tooltip="Open memory",
                    on_click=self._open_memory,
                ),
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    icon_color=_WHITE,
                    tooltip="Close",
                    on_click=lambda _: page.pop_dialog(),
                ),
            ],
            spacing=0,
            top=4,
            right=4,
        )
        body = ft.Container(  # the top padding keeps the photo clear of the tools
            content=ft.Column(
                [
                    ft.GestureDetector(
                        content=self.frame,
                        expand=True,
                        on_horizontal_drag_end=self._swiped,
                    ),
                    ft.Row([prev, caption, nxt]),
                ],
                spacing=0,
            ),
            padding=ft.Padding.only(top=52, bottom=8),
        )
        self.dialog = ft.AlertDialog(
            content=ft.Container(
                content=ft.Stack([body, tools]),
                width=page.width,
                height=page.height,
            ),
            bgcolor=ft.Colors.BLACK,
            shape=ft.RoundedRectangleBorder(radius=0),
            inset_padding=0,
            content_padding=0,
            on_dismiss=self._dismissed,
        )
        self._show()

    def open(self) -> None:
        self._prev_key_handler = self.page.on_keyboard_event
        self.page.on_keyboard_event = self._on_key
        self.page.show_dialog(self.dialog)
        self.page.update()

    def _show(self) -> None:
        name, memory = self.photos[self.index]
        path = storage.photo_path(name)
        self.frame.content = (
            ft.Image(src=path, fit=ft.BoxFit.CONTAIN, error_content=_placeholder())
            if os.path.exists(path)
            else _placeholder()
        )
        self.title.value = memory.title
        parts = [memory.day.strftime("%B %d, %Y"), time_since(memory.day)]
        if len(self.photos) > 1:
            parts.append(f"{self.index + 1} of {len(self.photos)}")
        self.subtitle.value = " · ".join(parts)

    def _step(self, step: int) -> None:
        self.index = (self.index + step) % len(self.photos)
        self._show()
        self.page.update()

    def _swiped(self, e: ft.DragEndEvent) -> None:
        if e.primary_velocity:  # a flick right shows the previous photo
            self._step(-1 if e.primary_velocity > 0 else 1)

    def _on_key(self, e: ft.KeyboardEvent) -> None:
        if e.key == "Arrow Left":
            self._step(-1)
        elif e.key == "Arrow Right":
            self._step(1)
        elif e.key == "Escape" and self.dialog.open:
            self.page.pop_dialog()

    def _open_memory(self, _) -> None:
        self.page.pop_dialog()
        self.on_open_memory(self.photos[self.index][1])

    def _dismissed(self, _) -> None:
        self.page.on_keyboard_event = self._prev_key_handler
        self.page.update()
