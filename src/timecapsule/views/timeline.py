"""Timeline view: a vertical rail of memories grouped by year and month.

Layout notes
------------
Every entry is an ``ft.Stack``. The card (the only *non-positioned* child)
determines the stack height; the rail line is a positioned child with
``top=0`` and ``bottom=0`` so it always matches the card height exactly.
This avoids ``CrossAxisAlignment.STRETCH`` inside ``ListView`` items, which
has unbounded height and breaks rendering of the whole list.
"""

from __future__ import annotations

import os
from collections.abc import Callable

import flet as ft

from .. import storage
from ..models import Memory
from ..state import AppState
from ..theme import card, category_color, highlight, list_padding
from ..utils import time_since
from .photo_viewer import PhotoViewer

# Rail geometry (px)
LINE_X = 19  # left edge of the 2px rail line (centered on x=20)
LINE_W = 2
DOT_SIZE = 14
CONTENT_LEFT = 48  # where cards / labels start
CARD_GAP = 14  # vertical gap between cards (drawn inside the stack)


def _rail_line() -> ft.Container:
    """A vertical line segment that fills its parent Stack's height."""
    return ft.Container(
        left=LINE_X,
        top=0,
        bottom=0,
        width=LINE_W,
        bgcolor=ft.Colors.OUTLINE_VARIANT,
    )


def _rail_dot(color: str, top: float, size: int = DOT_SIZE) -> ft.Container:
    return ft.Container(
        left=LINE_X + LINE_W / 2 - size / 2,
        top=top,
        width=size,
        height=size,
        border_radius=size / 2,
        bgcolor=color,
        border=ft.Border.all(2, ft.Colors.SURFACE),
    )


def _year_header(year: int) -> ft.Control:
    """The year in large type with a horizontal rule trailing off."""
    return ft.Container(
        content=ft.Row(
            [
                ft.Text(
                    str(year),
                    size=26,
                    weight=ft.FontWeight.W_800,
                    color=ft.Colors.PRIMARY,
                ),
                ft.Container(
                    height=1,
                    bgcolor=ft.Colors.OUTLINE_VARIANT,
                    expand=True,
                ),
            ],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.only(top=18, bottom=10),
    )


def _month_label(month_name: str) -> ft.Control:
    """A small muted month marker sitting on the rail."""
    label = ft.Container(
        content=ft.Text(
            month_name.upper(),
            size=11,
            weight=ft.FontWeight.W_600,
            color=ft.Colors.ON_SURFACE_VARIANT,
            style=ft.TextStyle(letter_spacing=1.2),
        ),
        margin=ft.Margin.only(left=CONTENT_LEFT, top=4, bottom=8),
    )
    return ft.Stack(
        [
            _rail_line(),
            _rail_dot(ft.Colors.OUTLINE_VARIANT, top=7, size=8),
            label,
        ]
    )


def _thumb_strip(
    memory: Memory, on_open: Callable[[Memory], None]
) -> ft.Control | None:
    thumbs: list[ft.Control] = []
    shown = 0
    photos = [(name, memory) for name in memory.photos]
    for i, name in enumerate(memory.photos[:4]):
        path = storage.thumb_path(name)
        if os.path.exists(path):
            shown += 1
            thumbs.append(
                ft.Container(
                    content=ft.Image(
                        src=path,
                        width=72,
                        height=72,
                        fit=ft.BoxFit.COVER,
                        border_radius=8,
                    ),
                    border_radius=8,
                    ink=True,
                    on_click=lambda e, i=i: PhotoViewer(
                        e.control.page, photos, i, on_open
                    ).open(),
                )
            )
    if not thumbs:
        return None
    extra = len(memory.photos) - shown
    if extra > 0:
        thumbs.append(
            ft.Container(
                content=ft.Text(f"+{extra}", weight=ft.FontWeight.BOLD),
                width=72,
                height=72,
                border_radius=8,
                bgcolor=ft.Colors.SECONDARY_CONTAINER,
                alignment=ft.Alignment.CENTER,
            )
        )
    return ft.Row(thumbs, spacing=6, run_spacing=6, wrap=True)  # wraps on a phone


def memory_card(
    memory: Memory,
    state: AppState,
    on_open: Callable[[Memory], None],
    on_delete: Callable[[Memory], None],
    on_change: Callable[[], None] = lambda: None,
) -> ft.Control:
    """The card body shown to the right of the rail."""
    color = category_color(state.categories, memory.category)

    def toggle_star(_) -> None:
        state.toggle_favorite(memory)
        on_change()

    muted = ft.Colors.ON_SURFACE_VARIANT
    head = ft.Row(
        [
            ft.Text(
                memory.day.strftime("%B %d, %Y"), size=12, color=muted, expand=True
            ),
            ft.IconButton(
                icon=ft.Icons.STAR if memory.favorite else ft.Icons.STAR_BORDER,
                icon_color=highlight() if memory.favorite else muted,
                icon_size=18,
                tooltip="Unstar memory" if memory.favorite else "Star memory",
                on_click=toggle_star,
            ),
            ft.IconButton(
                icon=ft.Icons.EDIT_OUTLINED,
                icon_color=muted,
                icon_size=18,
                tooltip="Edit memory",
                on_click=lambda _: on_open(memory),
            ),
            ft.IconButton(
                icon=ft.Icons.DELETE_OUTLINE,
                icon_color=muted,
                icon_size=18,
                tooltip="Delete memory",
                on_click=lambda _: on_delete(memory),
            ),
        ],
        spacing=0,
    )
    # The title and the age get a full line each, so neither wraps on a phone.
    title = ft.Text(memory.title, size=18, weight=ft.FontWeight.BOLD)
    since = ft.Text(
        time_since(memory.day),
        size=12,
        weight=ft.FontWeight.W_600,
        color=ft.Colors.PRIMARY,
    )
    body: list[ft.Control] = [ft.Column([head, title, since], spacing=2)]
    if memory.notes:
        body.append(
            ft.Text(memory.notes, max_lines=3, overflow=ft.TextOverflow.ELLIPSIS)
        )
    strip = _thumb_strip(memory, on_open)
    if strip:
        body.append(strip)
    if memory.category:
        # A tinted chip with a color dot: the name stays readable on any color.
        body.append(
            ft.Row(
                [
                    ft.Container(
                        content=ft.Row(
                            [
                                ft.Container(
                                    width=8, height=8, border_radius=4, bgcolor=color
                                ),
                                ft.Text(
                                    memory.category,
                                    size=11,
                                    weight=ft.FontWeight.W_600,
                                ),
                            ],
                            spacing=6,
                            tight=True,
                        ),
                        bgcolor=ft.Colors.with_opacity(0.14, color),
                        border_radius=20,
                        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                    )
                ]
            )
        )
    return card(
        ft.Column(body, spacing=10),
        padding=ft.Padding.only(left=18, right=8, top=6, bottom=16),
        ink=True,
        on_click=lambda _: on_open(memory),
    )


def _timeline_entry(
    memory: Memory,
    state: AppState,
    on_open: Callable[[Memory], None],
    on_delete: Callable[[Memory], None],
    on_change: Callable[[], None],
) -> ft.Control:
    """A memory card on the rail: line + category dot + card."""
    color = category_color(state.categories, memory.category)
    card = ft.Container(
        content=memory_card(memory, state, on_open, on_delete, on_change),
        margin=ft.Margin.only(left=CONTENT_LEFT, bottom=CARD_GAP),
    )
    return ft.Stack(
        [
            _rail_line(),
            _rail_dot(color, top=16),
            card,
        ]
    )


def empty_state(
    icon: ft.IconData, title: str, hint: str, expand: bool = False
) -> ft.Control:
    """What a tab shows when it has nothing to list: what is missing, and what to do."""
    return ft.Container(
        content=ft.Column(
            [
                ft.Container(
                    content=ft.Icon(icon, size=36, color=ft.Colors.PRIMARY),
                    width=80,
                    height=80,
                    border_radius=40,
                    bgcolor=ft.Colors.with_opacity(0.1, ft.Colors.PRIMARY),
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Text(
                    title,
                    size=16,
                    weight=ft.FontWeight.W_600,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(
                    hint,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=12,
        ),
        alignment=ft.Alignment.CENTER,
        padding=60,
        expand=expand,
    )


def _no_memories(query: str, starred: bool) -> ft.Control:
    if query:
        return empty_state(
            ft.Icons.SEARCH_OFF,
            f"No memories match \u201c{query}\u201d",
            "Try another word, or clear the search.",
        )
    if starred:
        return empty_state(
            ft.Icons.STAR_BORDER,
            "No starred memories yet",
            "Tap the star on a memory to keep it here.",
        )
    return empty_state(
        ft.Icons.AUTO_STORIES_OUTLINED,
        "No memories yet",
        "Add your first one with the + button.",
    )


def build_timeline(
    state: AppState,
    on_open: Callable[[Memory], None],
    on_delete: Callable[[Memory], None],
    header: ft.Control | None = None,
    on_change: Callable[[], None] = lambda: None,
) -> ft.Control:
    memories = state.filtered_memories()
    query = state.search.strip()
    controls: list[ft.Control] = []
    if header:
        controls.append(ft.Container(content=header, margin=ft.Margin.only(bottom=14)))

    def toggle_starred_only(_) -> None:
        state.favorites_only = not state.favorites_only
        on_change()

    # The filter shows once there is something to filter by.
    if state.favorites_only or any(m.favorite for m in state.memories):
        controls.append(
            ft.Row(
                [
                    ft.Chip(
                        label="Starred only",
                        leading=ft.Icon(ft.Icons.STAR, size=16, color=highlight()),
                        selected=state.favorites_only,
                        show_checkmark=False,  # it would cover the star
                        on_select=toggle_starred_only,
                    )
                ]
            )
        )
    if query and memories:
        count = len(memories)
        controls.append(
            ft.Container(
                content=ft.Text(
                    f"{count} memor{'y' if count == 1 else 'ies'}"
                    f" match \u201c{query}\u201d",
                    size=12,
                    italic=True,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                margin=ft.Margin.only(bottom=6),
            )
        )
    if not memories:
        controls.append(_no_memories(query, state.favorites_only))
    year: int | None = None
    month: int | None = None
    for m in memories:
        if m.day.year != year:
            year = m.day.year
            month = None
            controls.append(_year_header(year))
        if m.day.month != month:
            month = m.day.month
            controls.append(_month_label(m.day.strftime("%B")))
        controls.append(_timeline_entry(m, state, on_open, on_delete, on_change))
    return ft.ListView(controls, spacing=0, padding=list_padding(), expand=True)
