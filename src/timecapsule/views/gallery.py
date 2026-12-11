"""Gallery view: photo grid with a full-size viewer."""

from __future__ import annotations

import os
from collections.abc import Callable

import flet as ft

from .. import storage
from ..models import Memory
from ..state import AppState
from .photo_viewer import PhotoViewer


def build_gallery(
    page: ft.Page,
    state: AppState,
    on_open_memory: Callable[[Memory], None],
) -> ft.Control:
    photos = state.all_photos()
    if not photos:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(
                        ft.Icons.PHOTO_LIBRARY_OUTLINED,
                        size=64,
                        color=ft.Colors.OUTLINE,
                    ),
                    ft.Text(
                        "No photos yet — attach some to a memory",
                        color=ft.Colors.OUTLINE,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
            ),
            alignment=ft.Alignment.CENTER,
            expand=True,
        )

    shown = [(n, m) for n, m in photos if os.path.exists(storage.thumb_path(n))]
    tiles = [
        ft.Container(
            content=ft.Image(
                src=storage.thumb_path(name), fit=ft.BoxFit.COVER, border_radius=10
            ),
            tooltip=memory.title,
            ink=True,
            border_radius=10,
            on_click=lambda _, i=i: PhotoViewer(
                page, shown, i, on_open_memory
            ).open(),
        )
        for i, (name, memory) in enumerate(shown)
    ]

    return ft.GridView(
        tiles,
        expand=True,
        max_extent=180,
        spacing=10,
        run_spacing=10,
        padding=20,
        child_aspect_ratio=1,
    )
