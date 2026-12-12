"""Stats dashboard."""

from __future__ import annotations

from datetime import date

import flet as ft

from ..state import AppState
from ..theme import card, category_color, compact, highlight, list_padding
from ..utils import time_since, upcoming_anniversaries


def _stat_card(
    icon: str, label: str, value: str, color: str | None = None
) -> ft.Control:
    color = color or ft.Colors.PRIMARY
    return card(
        ft.Column(
            [
                ft.Container(
                    content=ft.Icon(icon, size=20, color=color),
                    width=36,
                    height=36,
                    border_radius=10,
                    bgcolor=ft.Colors.with_opacity(0.14, color),
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Text(value, size=26, weight=ft.FontWeight.W_800),
                ft.Text(label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            spacing=6,
        ),
        padding=12 if compact() else 20,
        expand=True,
    )


def _section(title: str, *controls: ft.Control) -> ft.Control:
    return card(
        ft.Column(
            [ft.Text(title, size=16, weight=ft.FontWeight.BOLD), *controls],
            spacing=12,
        ),
        padding=20,
    )


def build_stats(state: AppState) -> ft.Control:
    today = date.today()
    sections: list[ft.Control] = []

    # ---- headline cards
    total_photos = sum(len(m.photos) for m in state.memories)
    cards = [
        _stat_card(ft.Icons.AUTO_STORIES, "Memories", str(len(state.memories))),
        _stat_card(ft.Icons.PHOTO_CAMERA, "Photos", str(total_photos), highlight()),
    ]
    if state.memories:
        first = min(m.day for m in state.memories)
        span = (today - first).days
        if span > 0:
            cards.insert(
                0, _stat_card(ft.Icons.HISTORY, "Days of history", f"{span:,}")
            )
    # Equal heights, even when a label wraps on a phone.
    sections.append(
        ft.Row(
            cards,
            spacing=12,
            intrinsic_height=True,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH,
        )
    )

    # ---- memories by category
    if state.memories:
        counts: dict[str, int] = {}
        for m in state.memories:
            counts[m.category or "(none)"] = counts.get(m.category or "(none)", 0) + 1
        max_count = max(counts.values())
        bars = []
        for name, count in sorted(counts.items(), key=lambda kv: -kv[1]):
            color = category_color(state.categories, name)
            bars.append(
                ft.Row(
                    [
                        ft.Text(
                            name,
                            size=13,
                            width=90 if compact() else 140,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.ProgressBar(
                            value=count / max_count,
                            color=color,
                            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                            bar_height=10,
                            border_radius=5,
                            expand=True,
                        ),
                        ft.Text(
                            str(count),
                            size=13,
                            weight=ft.FontWeight.W_600,
                            width=24,
                            text_align=ft.TextAlign.RIGHT,
                        ),
                    ],
                    spacing=12,
                )
            )
        sections.append(_section("Memories by category", *bars))

    # ---- upcoming anniversaries
    upcoming = upcoming_anniversaries(state.memories, today, limit=5)
    if upcoming:
        rows = []
        for m, nxt_date, days_until in upcoming:
            when = (
                "Today!"
                if days_until == 0
                else ("Tomorrow" if days_until == 1 else f"in {days_until} days")
            )
            title = ft.Text(m.title, expand=True, overflow=ft.TextOverflow.ELLIPSIS)
            since = ft.Text(
                time_since(m.day), size=12, color=ft.Colors.ON_SURFACE_VARIANT
            )
            if compact():  # one line is too narrow: the age goes under the title
                title.expand = False
                middle = [ft.Column([title, since], spacing=0, expand=True)]
            else:
                middle = [title, since]
            rows.append(
                ft.Row(
                    [
                        ft.Icon(
                            ft.Icons.CAKE if days_until == 0 else ft.Icons.EVENT,
                            size=18,
                            color=ft.Colors.PRIMARY
                            if days_until == 0
                            else ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        *middle,
                        ft.Text(
                            f"{nxt_date.strftime('%b %d')} · {when}",
                            size=12,
                            weight=ft.FontWeight.BOLD if days_until <= 7 else None,
                        ),
                    ],
                    spacing=10,
                )
            )
        sections.append(_section("Upcoming anniversaries", *rows))

    return ft.ListView(sections, spacing=14, padding=list_padding(), expand=True)
