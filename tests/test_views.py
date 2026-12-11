"""Headless construction tests for every Flet view.

These build the control trees without a real ``ft.Page`` and assert their
structure, which catches layout/API regressions (e.g. the STRETCH-inside-
ListView bug that blanked the timeline) before the app is ever launched.
"""

from __future__ import annotations

import os
from datetime import date, timedelta

import flet as ft
import pytest

from timecapsule import storage
from timecapsule.views.gallery import build_gallery
from timecapsule.views.on_this_day import build_banner
from timecapsule.views.stats import build_stats
from timecapsule.views.timeline import build_timeline, memory_card

# ------------------------------------------------------------------ helpers

_CHILD_ATTRS = ("content", "controls", "title", "leading", "actions")


def walk(control):
    """Yield a control and all of its descendants."""
    yield control
    for attr in _CHILD_ATTRS:
        child = getattr(control, attr, None)
        if isinstance(child, (list, tuple)):
            for c in child:
                if isinstance(c, ft.BaseControl):
                    yield from walk(c)
        elif isinstance(child, ft.BaseControl):
            yield from walk(child)


def texts(control) -> list[str]:
    return [str(c.value) for c in walk(control) if isinstance(c, ft.Text)]


def _noop(_memory):
    pass


@pytest.fixture
def populated_state(state, make_memory):
    state.add(
        make_memory(
            title="Hike",
            day=date(2026, 3, 10),
            notes="Mountain trail",
            category="Adventures",
        )
    )
    state.add(make_memory(title="Dinner", day=date(2026, 3, 2)))
    state.add(make_memory(title="Concert", day=date(2025, 11, 20)))
    state.add(make_memory(title="First date", day=date(2022, 2, 14), category="Us"))
    return state


# ----------------------------------------------------------------- timeline


def test_timeline_renders_a_card_per_memory(populated_state):
    tl = build_timeline(populated_state, _noop, _noop)
    assert isinstance(tl, ft.ListView)
    all_text = texts(tl)
    for title in ("Hike", "Dinner", "Concert", "First date"):
        assert title in all_text


def test_timeline_year_and_month_headers(populated_state):
    tl = build_timeline(populated_state, _noop, _noop)
    all_text = texts(tl)
    assert "2026" in all_text
    assert "2025" in all_text
    assert "2022" in all_text
    # Month labels are uppercased; March appears once even with two entries
    assert all_text.count("MARCH") == 1
    assert "NOVEMBER" in all_text
    assert "FEBRUARY" in all_text


def test_timeline_no_stretch_rows_regression(populated_state):
    """STRETCH rows inside ListView items have unbounded height and blank
    the whole list -- the original 'only years show' bug."""
    tl = build_timeline(populated_state, _noop, _noop)
    for c in walk(tl):
        if isinstance(c, ft.Row):
            assert c.vertical_alignment != ft.CrossAxisAlignment.STRETCH


def test_timeline_empty_state(state):
    tl = build_timeline(state, _noop, _noop)
    assert any("No memories yet" in t for t in texts(tl))


def test_timeline_search_count_and_no_match_states(populated_state):
    populated_state.search = "hike"
    tl = build_timeline(populated_state, _noop, _noop)
    all_text = texts(tl)
    assert any("1 memory match" in t for t in all_text)
    assert "Dinner" not in all_text

    populated_state.search = "zzz"
    tl = build_timeline(populated_state, _noop, _noop)
    assert any("No memories match" in t for t in texts(tl))


def test_timeline_header_is_prepended(populated_state):
    header = ft.Text("BANNER")
    tl = build_timeline(populated_state, _noop, _noop, header=header)
    assert texts(tl)[0] == "BANNER"


def test_timeline_card_click_and_buttons_wired(populated_state):
    opened, deleted = [], []
    tl = build_timeline(populated_state, opened.append, deleted.append)
    buttons = [c for c in walk(tl) if isinstance(c, ft.IconButton)]
    # one edit + one delete button per memory
    assert len(buttons) == 2 * len(populated_state.memories)
    edit, delete = buttons[0], buttons[1]
    edit.on_click(None)
    delete.on_click(None)
    assert opened == [populated_state.filtered_memories()[0]]
    assert deleted == [populated_state.filtered_memories()[0]]


def test_memory_card_shows_photo_strip_and_overflow(state, make_memory, sample_png):
    names = [storage.import_photo(sample_png) for _ in range(5)]
    m = make_memory(title="Trip", photos=names)
    state.add(m)
    card = memory_card(m, state, _noop, _noop)
    images = [c for c in walk(card) if isinstance(c, ft.Image)]
    assert len(images) == 4  # capped at 4 thumbnails
    assert "+1" in texts(card)  # overflow badge


def test_memory_card_skips_missing_thumbnails(state, make_memory):
    m = make_memory(title="Ghost", photos=["missing.jpg"])
    state.add(m)
    card = memory_card(m, state, _noop, _noop)
    assert [c for c in walk(card) if isinstance(c, ft.Image)] == []


def test_memory_card_category_chip_uses_category_color(state, make_memory):
    m = make_memory(title="Tagged", category="Us")
    state.add(m)
    card = memory_card(m, state, _noop, _noop)
    chips = [
        c
        for c in walk(card)
        if isinstance(c, ft.Container) and c.bgcolor == state.categories["Us"]
    ]
    assert chips, "expected a chip tinted with the category color"
    assert "Us" in texts(card)


# ------------------------------------------------------------------ gallery


def test_gallery_empty_state(state):
    g = build_gallery(None, state, _noop)
    assert any("No photos yet" in t for t in texts(g))


def test_gallery_grid_has_tile_per_photo(state, make_memory, sample_png):
    names = [storage.import_photo(sample_png) for _ in range(3)]
    state.add(make_memory(title="Album", photos=names))
    g = build_gallery(None, state, _noop)
    assert isinstance(g, ft.GridView)
    assert len(g.controls) == 3


def test_gallery_skips_photos_without_thumbnails(state, make_memory, sample_png):
    name = storage.import_photo(sample_png)
    state.add(make_memory(title="Mixed", photos=[name, "missing.jpg"]))
    g = build_gallery(None, state, _noop)
    assert len(g.controls) == 1


# -------------------------------------------------------------------- stats


def test_stats_empty_state_builds(state):
    s = build_stats(state)
    all_text = texts(s)
    assert "Memories" in all_text
    assert "0" in all_text


def test_stats_counts_and_sections(populated_state):
    s = build_stats(populated_state)
    all_text = texts(s)
    assert "4" in all_text  # memory count
    assert "Memories by category" in all_text
    assert "Adventures" in all_text
    assert "Upcoming anniversaries" in all_text


# ------------------------------------------------------------------- banner


def test_banner_none_when_no_matches(state, make_memory):
    state.add(make_memory(day=date.today() - timedelta(days=1)))
    assert build_banner(state, _noop) is None


def test_banner_lists_on_this_day_matches(state, make_memory):
    today = date.today()
    anniversary = today.replace(year=today.year - 2)
    state.add(make_memory(title="Two years ago", day=anniversary))
    banner = build_banner(state, _noop)
    assert banner is not None
    all_text = texts(banner)
    assert "On this day" in all_text
    assert "Two years ago" in all_text


# ------------------------------------------------------------ memory dialog


def test_memory_dialog_offers_unknown_current_category(state, make_memory):
    from types import SimpleNamespace

    from timecapsule.views.memory_dialog import MemoryDialog

    memory = make_memory(category="Imported")
    dlg = MemoryDialog(SimpleNamespace(services=[]), state, memory, lambda: None)

    assert "Imported" in [o.key for o in dlg.category_dd.options]


def _stub_page():
    from types import SimpleNamespace

    noop = lambda *_: None
    return SimpleNamespace(
        services=[], pop_dialog=noop, update=noop, show_dialog=noop
    )


def test_memory_dialog_deletes_photo_files_only_when_saved(
    state, make_memory, sample_png
):
    from timecapsule.views.memory_dialog import MemoryDialog

    saved = storage.import_photo(sample_png)
    memory = make_memory(photos=[saved])
    state.add(memory)

    dlg = MemoryDialog(_stub_page(), state, memory, lambda: None)
    dlg.photos.remove(saved)  # what the X on a thumbnail does, minus the UI
    dlg.removed_photos.append(saved)
    dlg.added_photos.append(added := storage.import_photo(sample_png))
    dlg._cancel(None)
    assert os.path.exists(storage.photo_path(saved))  # cancel keeps saved photos
    assert not os.path.exists(storage.photo_path(added))  # ...and drops new ones

    dlg = MemoryDialog(_stub_page(), state, memory, lambda: None)
    dlg.photos.remove(saved)
    dlg.removed_photos.append(saved)
    dlg._save(None)
    assert not os.path.exists(storage.photo_path(saved))
    assert state.db.list_memories()[0].photos == []


def test_memory_dialog_delete_also_drops_photos_added_in_the_dialog(
    state, make_memory, sample_png
):
    from timecapsule.views.memory_dialog import MemoryDialog

    memory = make_memory()
    state.add(memory)
    dlg = MemoryDialog(_stub_page(), state, memory, lambda: None)
    added = storage.import_photo(sample_png)
    dlg.photos.append(added)
    dlg.added_photos.append(added)

    dlg._delete()

    assert state.memories == []
    assert not os.path.exists(storage.photo_path(added))


# -------------------------------------------------------------- date dialog


def _day_buttons(dlg) -> dict[str, ft.Control]:
    return {
        c.content: c
        for c in walk(dlg.dialog)
        if isinstance(c, (ft.Button, ft.OutlinedButton, ft.TextButton))
        and str(c.content).isdigit()
    }


def test_date_dialog_shows_the_month_with_the_chosen_day_filled():
    from timecapsule.views.date_dialog import DateDialog

    dlg = DateDialog(_stub_page(), date(2026, 12, 10), _noop)

    assert (dlg.month_dd.value, dlg.year_field.value) == ("12", "2026")
    days = _day_buttons(dlg)
    assert list(days) == [str(d) for d in range(1, 32)]
    assert [d for d, b in days.items() if isinstance(b, ft.FilledButton)] == ["10"]
    assert len(dlg.grid.controls) == 6  # fixed height: no jump between months
    assert texts(dlg.dialog)[:7] == ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    first_week = dlg.grid.controls[0].controls
    assert [type(c) for c in first_week[:2]] == [ft.Container] * 2  # Dec 1 is a Tue
    assert first_week[2].content == "1"


def test_date_dialog_navigates_by_arrows_month_and_typed_year():
    from timecapsule.views.date_dialog import DateDialog

    dlg = DateDialog(_stub_page(), date(2026, 12, 10), _noop)

    dlg._step(1)
    assert (dlg.month_dd.value, dlg.year_field.value) == ("1", "2027")
    assert not any(isinstance(b, ft.FilledButton) for b in _day_buttons(dlg).values())

    dlg.year_field.value = "1987"
    dlg._year_changed(None)
    dlg.month_dd.value = "2"
    dlg._month_selected(None)
    assert (dlg.year, dlg.month) == (1987, 2)
    assert list(_day_buttons(dlg))[-1] == "28"

    for typed in ("", "0"):  # mid-edit or out of range: keep showing the last month
        dlg.year_field.value = typed
        dlg._year_changed(None)
        assert dlg.year == 1987

    first = DateDialog(_stub_page(), date.min, _noop)
    first._step(-1)
    assert (first.year, first.month) == (1, 1)
    first._today(None)
    today = date.today()
    assert (first.year, first.month) == (today.year, today.month)
    assert isinstance(_day_buttons(first)[str(today.day)], ft.OutlinedButton)
    last = DateDialog(_stub_page(), date.max, _noop)
    last._step(1)
    assert (last.year, last.month) == (9999, 12)


def test_date_dialog_click_on_a_day_reports_it_and_memory_dialog_opens_it(state):
    from types import SimpleNamespace

    from timecapsule.views.date_dialog import DateDialog
    from timecapsule.views.memory_dialog import MemoryDialog

    picked = []
    dlg = DateDialog(_stub_page(), date(2026, 12, 10), picked.append)
    dlg._step(-1)
    _day_buttons(dlg)["24"].on_click(None)
    assert picked == [date(2026, 11, 24)]

    page = _stub_page()
    shown = []
    page.show_dialog = shown.append
    MemoryDialog(page, state, None, _noop)._pick_date(None)
    assert len(_day_buttons(SimpleNamespace(dialog=shown[0]))) >= 28


# --------------------------------------------------------------- ask dialog


def _ask(dlg, question: str = "When did we hike?") -> None:
    import asyncio

    dlg.question.value = question
    asyncio.run(dlg._ask())


def test_ask_dialog_builds_question_field_and_ask_button(state):
    from timecapsule.views.ask_dialog import AskDialog

    dlg = AskDialog(_stub_page(), state, _noop)

    assert isinstance(dlg.dialog, ft.AlertDialog)
    assert "Ask your memories" in texts(dlg.dialog)
    controls = list(walk(dlg.dialog))
    assert dlg.question in controls
    assert dlg.ask_button in controls
    assert dlg.progress in controls and dlg.progress.visible is False


def test_ask_dialog_shows_answer_and_cited_cards_that_open_the_memory(
    populated_state,
):
    from fakes import FakeClient, final, tool_call

    from timecapsule.views.ask_dialog import AskDialog

    hike = next(m for m in populated_state.memories if m.title == "Hike")
    client = FakeClient(
        [
            tool_call("search_memories", query="mountain trail hike", k=1),
            final("You hiked on March 10, 2026.", [hike.id]),
        ]
    )
    opened = []
    dlg = AskDialog(_stub_page(), populated_state, opened.append, client)

    _ask(dlg)

    assert dlg.answer.value == "You hiked on March 10, 2026."
    assert "Hike" in texts(dlg.cards)
    assert "March 10, 2026" in texts(dlg.cards)
    assert "tool round" in dlg.timing.value
    assert dlg.ask_button.disabled is False and dlg.progress.visible is False

    dlg.cards.controls[0].on_click(None)
    assert opened == [hike]  # the app's own object, not a copy


def test_ask_dialog_with_no_memories_does_not_call_the_model(state):
    from fakes import FakeClient

    from timecapsule.views.ask_dialog import NO_MEMORIES, AskDialog

    client = FakeClient()
    dlg = AskDialog(_stub_page(), state, _noop, client)

    _ask(dlg)

    assert dlg.answer.value == NO_MEMORIES
    assert client.chats == [] and client.embedded == []


def test_ask_dialog_ignores_an_empty_question(populated_state):
    from fakes import FakeClient

    from timecapsule.views.ask_dialog import AskDialog

    client = FakeClient()
    dlg = AskDialog(_stub_page(), populated_state, _noop, client)

    _ask(dlg, "   ")

    assert dlg.answer.value == ""
    assert client.chats == []


def test_ask_dialog_nothing_found_shows_fallback_without_cards(populated_state):
    from fakes import FakeClient, final

    from timecapsule.ai.ask import NOT_FOUND
    from timecapsule.views.ask_dialog import AskDialog

    dlg = AskDialog(
        _stub_page(), populated_state, _noop, FakeClient([final("No idea.", [])])
    )

    _ask(dlg, "When did we go to Mars?")

    assert dlg.answer.value == NOT_FOUND
    assert dlg.cards.controls == []


_INSTALLED = [
    {"name": "qwen2.5:7b", "capabilities": ["completion", "tools"]},
    {"name": "llama3.1:8b", "capabilities": ["completion", "tools"]},
    {"name": "gemma2:2b", "capabilities": ["completion"]},  # cannot call tools
    {"name": "nomic-embed-text:latest", "capabilities": ["embedding"]},
    {"name": "mxbai-embed-large:latest", "capabilities": ["embedding"]},
]


def _toggle_models(dlg) -> None:
    import asyncio

    asyncio.run(dlg._toggle_models())


def test_ask_dialog_model_picker_offers_installed_models_by_capability(state):
    from fakes import FakeClient

    from timecapsule.views.ask_dialog import AskDialog

    dlg = AskDialog(_stub_page(), state, _noop, FakeClient(models=_INSTALLED))
    assert dlg.models.visible is False

    _toggle_models(dlg)

    assert dlg.models.visible is True
    assert [o.key for o in dlg.chat_dd.options] == ["llama3.1:8b", "qwen2.5:7b"]
    assert dlg.chat_dd.value == "qwen2.5:7b"
    # ":latest" is dropped so the default name matches what Ollama lists
    assert [o.key for o in dlg.embed_dd.options] == [
        "mxbai-embed-large",
        "nomic-embed-text",
    ]
    assert dlg.embed_dd.value == "nomic-embed-text"

    _toggle_models(dlg)
    assert dlg.models.visible is False


def test_ask_dialog_model_picker_keeps_a_chosen_model_that_is_not_installed(state):
    from fakes import FakeClient

    from timecapsule.views.ask_dialog import AskDialog

    state.set_setting("ai_chat_model", "removed-model:1b")
    # An old Ollama reports no capabilities: every model is offered for both.
    client = FakeClient(models=[{"name": "qwen2.5:7b"}])
    dlg = AskDialog(_stub_page(), state, _noop, client)

    _toggle_models(dlg)

    assert [o.key for o in dlg.chat_dd.options] == ["qwen2.5:7b", "removed-model:1b"]
    assert dlg.chat_dd.value == "removed-model:1b"
    assert [o.key for o in dlg.embed_dd.options] == ["nomic-embed-text", "qwen2.5:7b"]


def test_ask_dialog_chosen_models_are_saved_and_used(populated_state):
    from types import SimpleNamespace

    from fakes import FakeClient, final

    from timecapsule.views.ask_dialog import AskDialog

    client = FakeClient([final("No idea.", [])], models=_INSTALLED)
    dlg = AskDialog(_stub_page(), populated_state, _noop, client)
    _toggle_models(dlg)

    dlg.chat_dd.on_select(SimpleNamespace(control=SimpleNamespace(value="llama3.1:8b")))
    dlg.embed_dd.on_select(
        SimpleNamespace(control=SimpleNamespace(value="mxbai-embed-large"))
    )
    _ask(dlg)

    assert populated_state.db.get_settings()["ai_chat_model"] == "llama3.1:8b"
    assert populated_state.db.get_settings()["ai_embed_model"] == "mxbai-embed-large"
    assert client.chats[0]["model"] == "llama3.1:8b"


def test_ask_dialog_model_picker_reports_ollama_down(state):
    from fakes import FakeClient

    from timecapsule.ai.client import OllamaUnavailable
    from timecapsule.views.ask_dialog import AskDialog

    client = FakeClient(models=OllamaUnavailable("down"))
    dlg = AskDialog(_stub_page(), state, _noop, client)

    _toggle_models(dlg)

    assert "Ollama isn't running" in dlg.answer.value
    # The settings still open: without Ollama, this is where Claude is chosen.
    assert dlg.models.visible is True
    assert [o.key for o in dlg.provider_dd.options] == ["ollama", "claude"]


def test_ask_dialog_friendly_errors(populated_state):
    from fakes import FakeClient

    from timecapsule.ai.client import (
        AIError,
        ModelMissing,
        OllamaTimeout,
        OllamaUnavailable,
    )
    from timecapsule.views.ask_dialog import AskDialog

    cases = [
        (OllamaUnavailable("down"), "Ollama isn't running"),
        (ModelMissing("qwen2.5:7b"), "ollama pull qwen2.5:7b"),
        (OllamaTimeout("slow"), "took too long"),
        (AIError("odd"), "Something went wrong"),
    ]
    for error, expected in cases:
        dlg = AskDialog(_stub_page(), populated_state, _noop, FakeClient([error]))

        _ask(dlg)

        assert expected in dlg.answer.value
        assert dlg.cards.controls == []
        assert dlg.ask_button.disabled is False  # ready for another try


def test_ask_dialog_switching_to_claude_shows_sign_in_and_privacy_line(state):
    import asyncio
    from types import SimpleNamespace

    from fakes import FakeClient

    from timecapsule.views.ask_dialog import AskDialog

    client = FakeClient(models=[{"name": "claude-opus-5-5"}, {"name": "claude-haiku-5-5"}])
    dlg = AskDialog(_stub_page(), state, _noop, client)
    assert "Nothing leaves your machine" in dlg.privacy.value
    _toggle_models(dlg)
    assert dlg.provider_dd.value == "ollama"
    assert dlg.sign_in_button.visible is False

    choice = SimpleNamespace(control=SimpleNamespace(value="claude"))
    asyncio.run(dlg.provider_dd.on_select(choice))

    assert state.db.get_settings()["ai_provider"] == "claude"
    assert "sent to Anthropic" in dlg.privacy.value
    assert dlg.sign_in_button.visible is True
    assert not hasattr(dlg, "key_field")  # signing in is the only way
    assert dlg.embed_dd.visible is False
    assert [o.key for o in dlg.chat_dd.options] == [
        "claude-haiku-5-5",
        "claude-opus-5-5",
    ]
    assert dlg.chat_dd.value == "claude-opus-5-5"

    # A new dialog remembers the provider.
    assert "sent to Anthropic" in AskDialog(_stub_page(), state, _noop).privacy.value


def test_ask_dialog_with_claude_uses_its_model_and_never_embeds(populated_state):
    from types import SimpleNamespace

    from fakes import FakeClient, final, tool_call

    from timecapsule.views.ask_dialog import AskDialog

    populated_state.set_setting("ai_provider", "claude")
    hike = next(m for m in populated_state.memories if m.title == "Hike")
    client = FakeClient(
        [
            tool_call("search_memories", query="mountain hike"),
            final("You hiked in March 2026.", [hike.id]),
        ]
    )
    dlg = AskDialog(_stub_page(), populated_state, _noop, client)
    dlg.chat_dd.on_select(SimpleNamespace(control=SimpleNamespace(value="claude-x")))

    _ask(dlg)

    assert dlg.answer.value == "You hiked in March 2026."
    assert populated_state.db.get_settings()["ai_claude_model"] == "claude-x"
    assert "ai_chat_model" not in populated_state.db.get_settings()
    assert client.chats[0]["model"] == "claude-x"
    assert client.embedded == []


def test_ask_dialog_shows_claude_errors_as_written(populated_state):
    from fakes import FakeClient

    from timecapsule.ai.claude import NOT_SIGNED_IN, ClaudeError
    from timecapsule.views.ask_dialog import AskDialog

    dlg = AskDialog(_stub_page(), populated_state, _noop, FakeClient([ClaudeError(NOT_SIGNED_IN)]))

    _ask(dlg)

    assert dlg.answer.value == NOT_SIGNED_IN

def _claude_dialog(state):
    from fakes import FakeClient

    from timecapsule.views.ask_dialog import AskDialog

    state.set_setting("ai_provider", "claude")
    dlg = AskDialog(
        _stub_page(), state, _noop, FakeClient(models=[{"name": "claude-opus-5-5"}])
    )
    _toggle_models(dlg)
    return dlg


def test_ask_dialog_signs_in_and_out_of_anthropic(state, monkeypatch):
    import asyncio

    from timecapsule.views import ask_dialog

    sign_ins = []
    monkeypatch.setattr(ask_dialog, "signed_in", lambda: bool(sign_ins))
    monkeypatch.setattr(ask_dialog, "sign_in", lambda: sign_ins.append(True))
    monkeypatch.setattr(ask_dialog, "sign_out", sign_ins.clear)
    dlg = _claude_dialog(state)
    assert dlg.sign_in_button.visible is True
    assert dlg.sign_in_button.content == "Sign in with Anthropic"

    asyncio.run(dlg.sign_in_button.on_click(None))
    assert dlg.sign_in_button.content == "Sign out of Anthropic"
    assert dlg.sign_in_button.disabled is False
    assert dlg.answer.value == ""

    asyncio.run(dlg.sign_in_button.on_click(None))
    assert dlg.sign_in_button.content == "Sign in with Anthropic"


def test_ask_dialog_shows_why_a_sign_in_failed(state, monkeypatch):
    import asyncio

    from timecapsule.ai.claude import ClaudeError
    from timecapsule.views import ask_dialog

    def refuse():
        raise ClaudeError("Signing in did not finish.")

    monkeypatch.setattr(ask_dialog, "signed_in", lambda: False)
    monkeypatch.setattr(ask_dialog, "sign_in", refuse)
    dlg = _claude_dialog(state)

    asyncio.run(dlg.sign_in_button.on_click(None))

    assert dlg.answer.value == "Signing in did not finish."
    assert dlg.sign_in_button.disabled is False
    assert dlg.sign_in_button.content == "Sign in with Anthropic"


# ---------------------------------------------------------------- phone


@pytest.fixture
def compact():
    from timecapsule import theme

    theme.set_compact(True)
    yield
    theme.set_compact(False)


PHONE_DIALOG_WIDTH = 360 - 2 * 16 - 2 * 24  # screen, dialog margin, its padding


def test_compact_date_dialog_fits_a_phone_and_keeps_every_control(compact):
    from timecapsule.views.date_dialog import DateDialog

    dlg = DateDialog(_stub_page(), date(2026, 12, 10), _noop)

    assert dlg.dialog.content.width <= PHONE_DIALOG_WIDTH
    week = dlg.grid.controls[1]
    assert sum(c.width for c in week.controls) + 6 * week.spacing <= PHONE_DIALOG_WIDTH
    header = dlg.dialog.content.content.controls[0]
    assert isinstance(header, ft.Column) and len(header.controls) == 2
    in_header = list(walk(header))
    assert dlg.month_dd in in_header and dlg.year_field in in_header
    assert "Today" in [c.content for c in in_header if isinstance(c, ft.TextButton)]
    assert len(_day_buttons(dlg)) == 31


def test_compact_stats_rows_fit_a_phone(populated_state, compact, make_memory):
    soon = date.today() + timedelta(days=3)
    populated_state.add(make_memory(title="Soon", day=soon.replace(year=2020)))
    s = build_stats(populated_state)

    assert {"Memories by category", "Upcoming anniversaries", "Soon"} <= set(texts(s))
    card_width = 360 - 2 * 20 - 2 * 20  # screen, list padding, section padding
    for row in (c for c in walk(s) if isinstance(c, ft.Row)):
        fixed = [c.width for c in row.controls if getattr(c, "width", None)]
        assert sum(fixed) + row.spacing * (len(row.controls) - 1) <= card_width
