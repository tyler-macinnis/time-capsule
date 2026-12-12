"""Gallery view: photo grid with a full-size viewer."""

from __future__ import annotations

import os
from collections.abc import Callable

import flet as ft

from .. import storage
from ..models import Memory
from ..state import AppState
from ..theme import RADIUS, list_padding
from .photo_viewer import PhotoViewer
from .timeline import empty_state


def build_gallery(
    page: ft.Page,
    state: AppState,
    on_open_memory: Callable[[Memory], None],
) -> ft.Control:
    photos = state.all_photos()
    if not photos:
        return empty_state(
            ft.Icons.PHOTO_LIBRARY_OUTLINED,
            "No photos yet",
            "Attach some to a memory and they show up here.",
            expand=True,
        )

    shown = [(n, m) for n, m in photos if os.path.exists(storage.thumb_path(n))]
    tiles = [
        ft.Container(
            content=ft.Image(
                src=storage.thumb_path(name), fit=ft.BoxFit.COVER, border_radius=RADIUS
            ),
            tooltip=memory.title,
            ink=True,
            border_radius=RADIUS,
            on_click=lambda _, i=i: PhotoViewer(
                page, shown, i, on_open_memory
            ).open(),
        )
        for i, (name, memory) in enumerate(shown)
    ]

    return ft.GridView(
        tiles,
        expand=True,
        max_extent=200,
        spacing=12,
        run_spacing=12,
        padding=list_padding(),
        child_aspect_ratio=1,
    )
