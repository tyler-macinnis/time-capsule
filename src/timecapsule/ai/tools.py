"""Read-only tools the chat model may call, with validated arguments."""

from __future__ import annotations

from datetime import date
from typing import Any

from ..models import Memory
from ..storage import Database
from .index import KeywordIndex, MemoryIndex

DEFAULT_K = 5
MAX_K = 10
MAX_QUERY_CHARS = 500
MAX_LISTED = 30
NOTES_PREVIEW_CHARS = 300

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_memories",
            "description": (
                "Find memories by meaning. Use for questions about a topic, "
                "place, person, or event, including when something happened."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to look for"},
                    "k": {
                        "type": "integer",
                        "description": f"How many results, 1-{MAX_K}",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_memories",
            "description": (
                "List every memory dated within a range, oldest first. Use only "
                "when the question names a day, month, year, or period."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {
                        "type": "string",
                        "description": "First day, YYYY-MM-DD",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "Last day, YYYY-MM-DD",
                    },
                    "category": {
                        "type": "string",
                        "description": "Only this category (optional)",
                    },
                },
                "required": ["start_date", "end_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_memory",
            "description": "Get one memory, with its full notes, by id.",
            "parameters": {
                "type": "object",
                "properties": {"id": {"type": "string"}},
                "required": ["id"],
            },
        },
    },
]


_ALLOWED_ARGS = {
    spec["function"]["name"]: set(spec["function"]["parameters"]["properties"])
    for spec in TOOL_SPECS
}


def _memory_json(memory: Memory, full_notes: bool = False) -> dict[str, Any]:
    notes = memory.notes
    if not full_notes and len(notes) > NOTES_PREVIEW_CHARS:
        notes = notes[:NOTES_PREVIEW_CHARS] + "…"
    return {
        "id": memory.id,
        "title": memory.title,
        "date": memory.day.isoformat(),
        "category": memory.category,
        "notes": notes,
    }


def _text(args: dict[str, Any], name: str) -> str:
    value = args.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _day(args: dict[str, Any], name: str) -> date:
    try:
        return date.fromisoformat(_text(args, name))
    except ValueError:
        raise ValueError(f"{name} must be a date like 2024-06-30") from None


class Toolbox:
    """Runs tool calls for one question and remembers what the model was shown.

    Every method only reads memories. Invalid calls come back as
    ``{"error": ...}`` so the model can correct itself; nothing here raises
    for bad arguments.
    """

    def __init__(self, db: Database, index: MemoryIndex | KeywordIndex) -> None:
        self.db = db
        self.index = index
        self.seen: dict[str, Memory] = {}  # every memory returned so far, by id
        self._handlers = {
            "search_memories": self._search_memories,
            "list_memories": self._list_memories,
            "get_memory": self._get_memory,
        }

    def call(self, name: Any, args: Any) -> dict[str, Any]:
        handler = self._handlers.get(name) if isinstance(name, str) else None
        if handler is None:
            return {"error": f"unknown tool {name!r}; tools are {list(self._handlers)}"}
        if not isinstance(args, dict):
            return {"error": "arguments must be a JSON object"}
        unknown = sorted(set(args) - _ALLOWED_ARGS[name])
        try:
            if unknown:
                raise ValueError(f"unknown arguments: {unknown}")
            return handler(args)
        except ValueError as exc:
            return {"error": str(exc)}

    def _show(self, memories: list[Memory], **extra: Any) -> dict[str, Any]:
        self.seen.update((m.id, m) for m in memories)
        return {"memories": [_memory_json(m) for m in memories], **extra}

    def _search_memories(self, args: dict[str, Any]) -> dict[str, Any]:
        query = _text(args, "query")
        if len(query) > MAX_QUERY_CHARS:
            raise ValueError(f"query must be at most {MAX_QUERY_CHARS} characters")
        k = args.get("k", DEFAULT_K)
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= MAX_K:
            raise ValueError(f"k must be an integer from 1 to {MAX_K}")
        return self._show([memory for memory, _ in self.index.search(query, k)])

    def _list_memories(self, args: dict[str, Any]) -> dict[str, Any]:
        start, end = _day(args, "start_date"), _day(args, "end_date")
        if start > end:
            raise ValueError("start_date must not be after end_date")
        memories = self.db.list_memories()
        category = args.get("category")
        if category not in (None, ""):
            if not isinstance(category, str):
                raise ValueError("category must be a string")
            known = {m.category.lower(): m.category for m in memories if m.category}
            if category.strip().lower() not in known:
                raise ValueError(
                    f"unknown category {category!r}; categories in use: "
                    f"{sorted(known.values())}"
                )
            wanted = category.strip().lower()
            memories = [m for m in memories if m.category.lower() == wanted]
        matches = sorted(
            (m for m in memories if start <= m.day <= end), key=lambda m: m.day
        )
        return self._show(
            matches[:MAX_LISTED],
            total=len(matches),
            truncated=len(matches) > MAX_LISTED,
        )

    def _get_memory(self, args: dict[str, Any]) -> dict[str, Any]:
        memory_id = _text(args, "id")
        for memory in self.db.list_memories():
            if memory.id == memory_id:
                self.seen[memory.id] = memory
                return {"memory": _memory_json(memory, full_notes=True)}
        raise ValueError(f"no memory has id {memory_id!r}")
