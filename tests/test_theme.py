"""Tests for theme accent handling and category colors."""

from __future__ import annotations

import pytest

from timecapsule import theme
from timecapsule.theme import (
    DEFAULT_ACCENT,
    FALLBACK_CATEGORY_COLOR,
    PRESETS,
    accent,
    category_color,
    is_valid_hex,
    set_accent,
)


@pytest.fixture(autouse=True)
def reset_accent():
    yield
    theme.set_accent(DEFAULT_ACCENT)


def test_set_accent_valid_hex():
    set_accent("#0288D1")
    assert accent() == "#0288D1"


@pytest.mark.parametrize("bad", ["red", "#12345", "#1234567", "0288D1", "", None])
def test_set_accent_invalid_falls_back_to_default(bad):
    set_accent("#0288D1")
    set_accent(bad)
    assert accent() == DEFAULT_ACCENT


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ("#E91E63", True),
        ("#abcdef", True),
        ("#ABCDEF", True),
        ("#GGGGGG", False),
        ("#FFF", False),
        ("FFFFFF", False),
        ("", False),
        (None, False),
    ],
)
def test_is_valid_hex(value, valid):
    assert is_valid_hex(value) is valid


def test_presets_are_valid_hex():
    assert PRESETS  # non-empty
    for name, color in PRESETS.items():
        assert is_valid_hex(color), f"preset {name} has invalid color {color}"


def test_category_color_lookup_and_fallback():
    categories = {"Us": "#E91E63"}
    assert category_color(categories, "Us") == "#E91E63"
    assert category_color(categories, "Unknown") == FALLBACK_CATEGORY_COLOR
    assert category_color(categories, "") == FALLBACK_CATEGORY_COLOR


@pytest.mark.parametrize(
    ("fill", "icon"),
    [("#E91E63", "#FFFFFF"), ("#3F51B5", "#FFFFFF"), ("#FFB300", "#000000")],
)
def test_on_color_keeps_an_icon_readable_on_its_fill(fill, icon):
    assert theme.on_color(fill) == icon


def test_apply_theme_builds_light_and_dark_around_the_accent():
    from types import SimpleNamespace

    set_accent("#0288D1")
    page = SimpleNamespace()
    theme.apply_theme(page)

    assert page.theme.color_scheme_seed == page.dark_theme.color_scheme_seed == "#0288D1"
    assert page.theme.scaffold_bgcolor != page.dark_theme.scaffold_bgcolor
    assert page.theme.floating_action_button_theme.bgcolor == "#0288D1"


def test_highlight_set_and_fallback():
    theme.set_highlight("#0288D1")
    assert theme.highlight() == "#0288D1"
    theme.set_highlight("nope")
    assert theme.highlight() == theme.GOLD


@pytest.mark.parametrize(
    ("name", "mode"),
    [("light", "light"), ("dark", "dark"), ("system", "system"), (None, "dark"), ("x", "dark")],
)
def test_theme_mode_parses_setting(name, mode):
    assert theme.theme_mode(name).value == mode
