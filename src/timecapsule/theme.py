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

# Surfaces are warm paper in light mode and warm charcoal in dark. The accent
# does not tint them, so every accent reads as ink on the same page.
# "lowest" is the card color in both modes: lighter than the page behind it.
_NEUTRALS: dict[bool, dict[str, str]] = {
    False: {
        "surface": "#FFFBEB",
        "surface_container_lowest": "#FFFFFF",
        "surface_container_low": "#FBF5EA",
        "surface_container": "#F8F3F0",
        "surface_container_high": "#F4EDE7",
        "surface_container_highest": "#F1E8E2",
        "on_surface": "#0F172A",
        "on_surface_variant": "#475569",
        "outline": "#78716C",
        "outline_variant": "#E7DCD3",
    },
    True: {
        "surface": "#1C1917",
        "surface_container_lowest": "#292524",
        "surface_container_low": "#211E1C",
        "surface_container": "#262220",
        "surface_container_high": "#2C2725",
        "surface_container_highest": "#38322E",
        "on_surface": "#F5F1EC",
        "on_surface_variant": "#C4BAB1",
        "outline": "#9A8F86",
        "outline_variant": "#3F3833",
    },
}

CARD = ft.Colors.SURFACE_CONTAINER_LOWEST
RADIUS = 16  # cards and other large surfaces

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
    """The current accent color (hex).

    Use it for fills. Text and icons on a surface take ``ft.Colors.PRIMARY``,
    which the theme derives from the accent with enough contrast in both modes.
    """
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


def on_color(color: str) -> str:
    """White or black for an icon on a fill of this hex color.

    White unless it would fall under 3:1 against the fill, the WCAG minimum
    for icons.
    """
    channels = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    )
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#000000" if luminance > 0.3 else "#FFFFFF"


def theme_mode(name: str | None) -> ft.ThemeMode:
    """The stored mode setting ("light", "dark", "system"); anything else is dark."""
    try:
        return ft.ThemeMode(name)
    except ValueError:
        return ft.ThemeMode.DARK


def _theme(dark: bool) -> ft.Theme:
    neutrals = _NEUTRALS[dark]
    card = neutrals["surface_container_lowest"]
    tint = ft.Colors.with_opacity(0.16, _accent)
    return ft.Theme(
        color_scheme_seed=_accent,
        color_scheme=ft.ColorScheme(**neutrals, surface_tint=ft.Colors.TRANSPARENT),
        use_material3=True,
        visual_density=ft.VisualDensity.COMFORTABLE,
        # The page background is otherwise still derived from the seed.
        scaffold_bgcolor=neutrals["surface"],
        divider_color=neutrals["outline_variant"],
        appbar_theme=ft.AppBarTheme(
            bgcolor=neutrals["surface"], elevation=0, elevation_on_scroll=0
        ),
        dialog_theme=ft.DialogTheme(
            bgcolor=card,
            shape=ft.RoundedRectangleBorder(radius=24),
        ),
        floating_action_button_theme=ft.FloatingActionButtonTheme(
            bgcolor=_accent,
            foreground_color=on_color(_accent),
            shape=ft.RoundedRectangleBorder(radius=18),
        ),
        navigation_rail_theme=ft.NavigationRailTheme(
            bgcolor=neutrals["surface"], indicator_color=tint
        ),
        navigation_bar_theme=ft.NavigationBarTheme(
            bgcolor=card, indicator_color=tint, elevation=0
        ),
        popup_menu_theme=ft.PopupMenuTheme(
            color=card, shape=ft.RoundedRectangleBorder(radius=14)
        ),
        snackbar_theme=ft.SnackBarTheme(
            behavior=ft.SnackBarBehavior.FLOATING,
            shape=ft.RoundedRectangleBorder(radius=12),
            width=None if _compact else 420,  # a phone uses its full width
        ),
    )


def apply_theme(page: ft.Page) -> None:
    page.theme = _theme(dark=False)
    page.dark_theme = _theme(dark=True)


def card(content: ft.Control, **kwargs) -> ft.Container:
    """A raised surface: the look every card in the app shares."""
    look = {
        "bgcolor": CARD,
        "border": ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        "border_radius": RADIUS,
        "shadow": ft.BoxShadow(
            blur_radius=16,
            offset=ft.Offset(0, 4),
            color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
        ),
    }
    return ft.Container(content=content, **(look | kwargs))


def alert_dialog(**kwargs) -> ft.AlertDialog:
    """An ``ft.AlertDialog`` that fits a phone: build every dialog with this.

    The default 40px side margin leaves a phone's dialogs too narrow to use
    (the date grid is cut off). Flet 0.85.3 ignores ``DialogTheme.inset_padding``,
    so each dialog has to carry the margin itself.
    """
    if _compact:
        kwargs.setdefault("inset_padding", 16)
    return ft.AlertDialog(**kwargs)


def list_padding() -> ft.Padding:
    """Padding for a tab's scrolling list.

    On a phone the bottom leaves room to scroll the last item clear of the
    add button, which floats over the list there.
    """
    return ft.Padding.only(left=20, top=20, right=20, bottom=96 if _compact else 20)


def category_color(categories: dict[str, str], name: str) -> str:
    return categories.get(name, FALLBACK_CATEGORY_COLOR)
