"""Model-callable tools: validation, date filtering, and read-only behavior."""

from __future__ import annotations

from datetime import date

import pytest
from fakes import FakeClient

from timecapsule.ai.index import MemoryIndex
from timecapsule.ai.tools import MAX_K, NOTES_PREVIEW_CHARS, TOOL_SPECS, Toolbox


@pytest.fixture
def memories(db, make_memory):
    items = {
        "beach": make_memory(
            title="Beach day",
            day=date(2024, 7, 6),
            notes="sand waves ocean",
            category="Adventures",
        ),
        "dinner": make_memory(
            title="Anniversary dinner",
            day=date(2024, 10, 12),
            notes="pasta candles",
            category="Us",
        ),
        "hike": make_memory(
            title="Autumn hike",
            day=date(2025, 10, 4),
            notes="leaves trail " + "x" * 400,
            category="Adventures",
        ),
    }
    for memory in items.values():
        db.upsert_memory(memory)
    return items


@pytest.fixture
def toolbox(db, memories):
    return Toolbox(db, MemoryIndex(db, FakeClient()))


def ids(result) -> list[str]:
    return [m["id"] for m in result["memories"]]


# ------------------------------------------------------------------ dispatch


def test_specs_describe_exactly_the_three_tools():
    names = [spec["function"]["name"] for spec in TOOL_SPECS]
    assert names == ["search_memories", "list_memories", "get_memory"]


@pytest.mark.parametrize(
    ("name", "args", "message"),
    [
        ("delete_memory", {"id": "x"}, "unknown tool"),
        (None, {}, "unknown tool"),
        ("get_memory", "not an object", "JSON object"),
        ("get_memory", {"id": "x", "force": True}, "unknown arguments"),
        ("search_memories", {}, "query must be"),
        ("search_memories", {"query": "   "}, "query must be"),
        ("search_memories", {"query": 7}, "query must be"),
        ("search_memories", {"query": "x" * 501}, "at most"),
        ("search_memories", {"query": "beach", "k": 0}, "k must be"),
        ("search_memories", {"query": "beach", "k": MAX_K + 1}, "k must be"),
        ("search_memories", {"query": "beach", "k": "3"}, "k must be"),
        ("search_memories", {"query": "beach", "k": True}, "k must be"),
        ("list_memories", {"start_date": "2024-01-01"}, "end_date must be"),
        (
            "list_memories",
            {"start_date": "last year", "end_date": "2024-12-31"},
            "start_date must be a date",
        ),
        (
            "list_memories",
            {"start_date": "2024-12-31", "end_date": "2024-01-01"},
            "must not be after",
        ),
        (
            "list_memories",
            {"start_date": "2024-01-01", "end_date": "2024-12-31", "category": "Work"},
            "unknown category",
        ),
        ("get_memory", {"id": ""}, "id must be"),
        ("get_memory", {"id": "no-such-id"}, "no memory has id"),
    ],
)
def test_invalid_calls_return_an_error_not_an_exception(toolbox, name, args, message):
    result = toolbox.call(name, args)
    assert message in result["error"]
    assert toolbox.seen == {}


# -------------------------------------------------------------------- tools


def test_search_memories_returns_the_best_match_and_records_it(toolbox, memories):
    result = toolbox.call("search_memories", {"query": "ocean waves", "k": 1})
    assert ids(result) == [memories["beach"].id]
    assert result["memories"][0]["date"] == "2024-07-06"
    assert list(toolbox.seen) == [memories["beach"].id]


def test_search_memories_shortens_long_notes(toolbox, memories):
    result = toolbox.call("search_memories", {"query": "leaves trail", "k": 1})
    assert len(result["memories"][0]["notes"]) == NOTES_PREVIEW_CHARS + 1


def test_list_memories_filters_by_inclusive_date_range(toolbox, memories):
    result = toolbox.call(
        "list_memories", {"start_date": "2024-07-06", "end_date": "2024-10-12"}
    )
    # oldest first
    assert ids(result) == [memories["beach"].id, memories["dinner"].id]
    assert result["total"] == 2
    assert result["truncated"] is False


def test_list_memories_filters_by_category_ignoring_case(toolbox, memories):
    result = toolbox.call(
        "list_memories",
        {"start_date": "2024-01-01", "end_date": "2025-12-31", "category": "adventures"},
    )
    assert ids(result) == [memories["beach"].id, memories["hike"].id]


def test_list_memories_with_no_matches_is_empty_not_an_error(toolbox):
    result = toolbox.call(
        "list_memories", {"start_date": "2019-01-01", "end_date": "2019-12-31"}
    )
    assert result == {"memories": [], "total": 0, "truncated": False}


def test_get_memory_returns_full_notes(toolbox, memories):
    result = toolbox.call("get_memory", {"id": memories["hike"].id})
    assert result["memory"]["notes"] == memories["hike"].notes
    assert memories["hike"].id in toolbox.seen


def test_tools_never_change_memories(db, toolbox, memories):
    before = sorted(db.list_memories(), key=lambda m: m.id)

    toolbox.call("search_memories", {"query": "ocean"})
    toolbox.call("list_memories", {"start_date": "2000-01-01", "end_date": "2030-01-01"})
    toolbox.call("get_memory", {"id": memories["beach"].id})
    toolbox.call("delete_memory", {"id": memories["beach"].id})

    assert sorted(db.list_memories(), key=lambda m: m.id) == before
