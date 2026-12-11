"""Theme: user-customizable accent palette for light and dark modes."""

from __future__ import annotations

import re

import flet as ft

DEFAULT_ACCENT = "#E91E63"  # rose
GOLD = "#FFB300"

FALLBACK_CATEGORY_COLOR = "#9E9E9E"

# Named theme presets the user can pick from
PRESETS: dict[str, str] = {
    "Rose": "#E91E63",
    "Lavender": "#9575CD",
    "Ocean": "#0288D1",
    "Forest": "#388E3C",
    "Sunset": "#F4511E",
    "Gold": "#FFB300",
    "Plum": "#8E24AA",
    "Slate": "#546E7A",
    "Crimson": "#D32F2F",
    "Coral": "#FF7043",
    "Lime": "#9E9D24",
    "Mint": "#26A69A",
    "Teal": "#00838F",
    "Sky": "#42A5F5",
    "Indigo": "#3F51B5",
    "Mocha": "#795548",
}

_accent = DEFAULT_ACCENT
_highlight = GOLD
_compact = False


def compact() -> bool:
    """True on a phone, where views use sizes that fit a narrow screen."""
    return _compact


def set_compact(value: bool) -> None:
    global _compact
    _compact = value


def accent() -> str:
    """The current accent color (hex)."""
    return _accent


def set_accent(color: str) -> None:
    global _accent
    _accent = color if is_valid_hex(color) else DEFAULT_ACCENT


def highlight() -> str:
    """The current highlight color (hex): the secondary pop of color."""
    return _highlight


def set_highlight(color: str) -> None:
    global _highlight
    _highlight = color if is_valid_hex(color) else GOLD


def is_valid_hex(color: str) -> bool:
    return bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", color or ""))


def theme_mode(name: str | None) -> ft.ThemeMode:
    """The stored mode setting ("light", "dark", "system"); anything else is dark."""
    try:
        return ft.ThemeMode(name)
    except ValueError:
        return ft.ThemeMode.DARK


def apply_theme(page: ft.Page) -> None:
    # On a phone the default 40px margin leaves dialogs too narrow to use.
    dialogs = ft.DialogTheme(inset_padding=16) if _compact else None
    page.theme = ft.Theme(
        color_scheme_seed=_accent,
        use_material3=True,
        visual_density=ft.VisualDensity.COMFORTABLE,
        dialog_theme=dialogs,
    )
    page.dark_theme = ft.Theme(
        color_scheme_seed=_accent,
        use_material3=True,
        visual_density=ft.VisualDensity.COMFORTABLE,
        dialog_theme=dialogs,
    )


def category_color(categories: dict[str, str], name: str) -> str:
    return categories.get(name, FALLBACK_CATEGORY_COLOR)
