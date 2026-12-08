"""Answer a question from the user's memories, with validated citations."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ..models import Memory
from ..storage import Database
from .client import DEFAULT_CHAT_MODEL, DEFAULT_EMBED_MODEL, LLMClient
from .index import KeywordIndex, MemoryIndex
from .tools import TOOL_SPECS, Toolbox

MAX_TOOL_ROUNDS = 4
NOT_FOUND = "I couldn't find that in your memories."

# Added to the system prompt when search_memories is word matching.
KEYWORD_HINT = """
search_memories matches words, not meaning. Search with a few distinctive \
keywords, and if nothing relevant comes back, try synonyms or related words.
"""

SYSTEM_PROMPT = """\
You answer questions about the user's personal memory journal.
Today is {today}.

How to work:
1. Look memories up with a tool before answering. Never answer from your own \
knowledge.
2. Use search_memories for anything about a topic, person, place, or event, \
including "when did X happen". Use list_memories only when the question \
itself names a date or period, such as "last October" or "in 2020".
3. If the results do not answer the question, try once more with a different \
query or tool.
4. Answer only with what the memories explicitly say. Do not infer names, \
relationships, or dates that are not written there. If the memories do not \
answer the question, say you don't know.

Your final message must be this JSON object and nothing else:
{{"answer": "<one or two sentences>", "memory_ids": ["<id>", ...]}}
memory_ids lists the id of every memory the answer relies on, copied exactly \
from the tool results. Use [] when you don't know.
"""

ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "memory_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "memory_ids"],
}


@dataclass
class AskResult:
    answer: str
    memories: list[Memory] = field(default_factory=list)  # the cited ones
    seconds: float = 0.0
    tool_rounds: int = 0
    retried: bool = False


def _parse_answer(content: str, seen: dict[str, Memory]) -> tuple[str, list[str]]:
    """Validate the model's final reply; ValueError says what is wrong with it."""
    # Models often wrap JSON in prose or a code fence: take the outermost object.
    start, end = content.find("{"), content.rfind("}")
    try:
        data = json.loads(content[start : end + 1])
    except ValueError:
        raise ValueError("the reply was not valid JSON") from None
    answer = data.get("answer") if isinstance(data, dict) else None
    ids = data.get("memory_ids") if isinstance(data, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError('"answer" must be a non-empty string')
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise ValueError('"memory_ids" must be a list of strings')
    unknown = [i for i in ids if i not in seen]
    if unknown:
        raise ValueError(f"these memory_ids were not returned by any tool: {unknown}")
    return answer.strip(), list(dict.fromkeys(ids))


def ask(
    question: str,
    db: Database,
    client: LLMClient,
    *,
    chat_model: str = DEFAULT_CHAT_MODEL,
    embed_model: str | None = DEFAULT_EMBED_MODEL,
    today: date | None = None,
) -> AskResult:
    """Run the tool-calling loop for one question.

    With embed_model=None the client is never asked to embed: memories are
    searched by keyword instead.

    Raises AIError if the model server cannot be used. Anything the model
    gets wrong (bad tool arguments, invalid JSON, made-up citations) ends in
    a retry or the NOT_FOUND answer instead.
    """
    started = time.perf_counter()
    index = MemoryIndex(db, client, embed_model) if embed_model else KeywordIndex(db)
    toolbox = Toolbox(db, index)
    today_text = (today or date.today()).strftime("%A, %B %d, %Y")
    system = SYSTEM_PROMPT.format(today=today_text)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system if embed_model else system + KEYWORD_HINT},
        {"role": "user", "content": question},
    ]

    rounds = 0
    while True:
        # Once the budget is spent the model gets no tools, so it must answer.
        out_of_rounds = rounds == MAX_TOOL_ROUNDS
        reply = client.chat(
            chat_model,
            messages,
            tools=None if out_of_rounds else TOOL_SPECS,
            response_format=ANSWER_SCHEMA if out_of_rounds else None,
        )
        calls = reply.get("tool_calls")
        if out_of_rounds or not calls:
            break
        rounds += 1
        messages.append(reply)
        for call in calls:
            function = call.get("function") or {}
            name, args = function.get("name"), function.get("arguments")
            if isinstance(args, str):  # some models send the object as a string
                try:
                    args = json.loads(args)
                except ValueError:
                    pass  # the toolbox reports it to the model
            messages.append(
                {
                    "role": "tool",
                    "tool_name": str(name),
                    "content": json.dumps(toolbox.call(name, args)),
                }
            )

    content = str(reply.get("content") or "")
    retried = False
    try:
        answer, ids = _parse_answer(content, toolbox.seen)
    except ValueError as problem:
        retried = True
        messages += [
            {"role": "assistant", "content": content},
            {
                "role": "user",
                "content": f"That reply was rejected: {problem}. Reply again with "
                "JSON only, citing only ids that appear in the tool results.",
            },
        ]
        retry = client.chat(chat_model, messages, response_format=ANSWER_SCHEMA)
        try:
            answer, ids = _parse_answer(str(retry.get("content") or ""), toolbox.seen)
        except ValueError:
            answer, ids = NOT_FOUND, []

    # An answer that cites nothing is not grounded in a memory: never show it
    # as fact.
    if not ids:
        answer = NOT_FOUND
    return AskResult(
        answer=answer,
        memories=[toolbox.seen[i] for i in ids],
        seconds=time.perf_counter() - started,
        tool_rounds=rounds,
        retried=retried,
    )
