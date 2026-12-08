"""The ask loop: tool dispatch, round cap, answer and citation validation."""

from __future__ import annotations

import json
from datetime import date

import pytest
from fakes import FakeClient, final, tool_call

from timecapsule.ai.ask import ANSWER_SCHEMA, MAX_TOOL_ROUNDS, NOT_FOUND, ask
from timecapsule.ai.client import OllamaUnavailable
from timecapsule.ai.tools import TOOL_SPECS


@pytest.fixture
def beach(db, make_memory):
    memory = make_memory(
        title="Beach day", day=date(2024, 7, 6), notes="sand waves ocean"
    )
    db.upsert_memory(memory)
    db.upsert_memory(make_memory(title="Graduation", notes="diploma ceremony"))
    return memory


def search(query: str = "ocean beach") -> dict:
    return tool_call("search_memories", query=query, k=1)


def tool_results(client: FakeClient, chat_number: int) -> list[dict]:
    """The tool results the model had been given by its Nth chat call."""
    return [
        json.loads(m["content"])
        for m in client.chats[chat_number]["messages"]
        if m["role"] == "tool"
    ]


def test_answer_cites_the_memory_a_tool_returned(db, beach):
    client = FakeClient([search(), final("You went on July 6, 2024.", [beach.id])])

    result = ask("When did we go to the beach?", db, client)

    assert result.answer == "You went on July 6, 2024."
    assert [m.id for m in result.memories] == [beach.id]
    assert result.tool_rounds == 1
    assert result.retried is False
    assert result.seconds > 0
    # The second chat call carried the search result back to the model.
    assert tool_results(client, 1)[0]["memories"][0]["id"] == beach.id


def test_prompt_states_today_and_offers_the_tools(db, beach):
    client = FakeClient([final("Nothing.", [])])

    ask("What happened last October?", db, client, today=date(2026, 12, 6))

    first = client.chats[0]
    assert "December 06, 2026" in first["messages"][0]["content"]
    assert first["messages"][1] == {
        "role": "user",
        "content": "What happened last October?",
    }
    assert first["tools"] == TOOL_SPECS


def test_bad_tool_arguments_go_back_to_the_model_as_an_error(db, beach):
    client = FakeClient(
        [
            tool_call("list_memories", start_date="July", end_date="2024-07-31"),
            search(),
            final("July 6, 2024.", [beach.id]),
        ]
    )

    result = ask("When was the beach trip?", db, client)

    assert "start_date must be a date" in tool_results(client, 1)[0]["error"]
    assert [m.id for m in result.memories] == [beach.id]
    assert result.tool_rounds == 2


def test_arguments_sent_as_a_json_string_are_accepted(db, beach):
    call = search()
    call["tool_calls"][0]["function"]["arguments"] = '{"query": "ocean", "k": 1}'
    client = FakeClient([call, final("July 6, 2024.", [beach.id])])

    assert ask("Beach?", db, client).memories == [beach]


def test_tool_rounds_are_capped(db, beach):
    endless = [search() for _ in range(MAX_TOOL_ROUNDS + 3)]
    client = FakeClient([*endless[:MAX_TOOL_ROUNDS], final("July 6.", [beach.id])])

    result = ask("Beach?", db, client)

    assert result.tool_rounds == MAX_TOOL_ROUNDS
    assert len(client.chats) == MAX_TOOL_ROUNDS + 1
    # The last call withholds the tools and demands the answer format.
    assert client.chats[-1]["tools"] is None
    assert client.chats[-1]["format"] == ANSWER_SCHEMA
    assert [m.id for m in result.memories] == [beach.id]


def test_hallucinated_citation_is_rejected_then_corrected_on_retry(db, beach):
    client = FakeClient(
        [
            search(),
            final("You went in 2019.", ["made-up-id"]),
            final("You went on July 6, 2024.", [beach.id]),
        ]
    )

    result = ask("When did we go to the beach?", db, client)

    assert result.retried is True
    assert result.answer == "You went on July 6, 2024."
    assert [m.id for m in result.memories] == [beach.id]
    retry = client.chats[-1]
    assert "made-up-id" in retry["messages"][-1]["content"]
    assert retry["format"] == ANSWER_SCHEMA
    assert retry["tools"] is None


def test_id_of_a_real_memory_no_tool_returned_is_also_rejected(db, beach, make_memory):
    other = make_memory(title="Secret")
    db.upsert_memory(other)
    client = FakeClient(
        [search(), final("It was secret.", [other.id]), final("Still.", [other.id])]
    )

    result = ask("Beach?", db, client)

    assert result.answer == NOT_FOUND
    assert result.memories == []


@pytest.mark.parametrize(
    "bad_reply",
    [
        "You went to the beach in July.",
        '{"answer": "July"',
        '{"answer": "", "memory_ids": []}',
        '{"answer": "July", "memory_ids": "all of them"}',
        "[1, 2, 3]",
        "",
    ],
)
def test_invalid_reply_twice_falls_back(db, beach, bad_reply):
    reply = {"role": "assistant", "content": bad_reply}
    client = FakeClient([search(), reply, reply])

    result = ask("When did we go to the beach?", db, client)

    assert result.answer == NOT_FOUND
    assert result.memories == []
    assert result.retried is True
    assert len(client.chats) == 3  # one retry, no more


def test_json_inside_a_code_fence_is_accepted(db, beach):
    fenced = "```json\n" + final("July 6, 2024.", [beach.id])["content"] + "\n```"
    client = FakeClient([search(), {"role": "assistant", "content": fenced}])

    result = ask("Beach?", db, client)

    assert result.answer == "July 6, 2024."
    assert result.retried is False


def test_answer_without_citations_is_never_shown_as_fact(db, beach):
    client = FakeClient([search(), final("You went to Hawaii in 2019.", [])])

    result = ask("When did we go to Hawaii?", db, client)

    assert result.answer == NOT_FOUND
    assert result.memories == []
    assert result.retried is False


def test_duplicate_citations_are_collapsed(db, beach):
    client = FakeClient([search(), final("July 6, 2024.", [beach.id, beach.id])])
    assert ask("Beach?", db, client).memories == [beach]


def test_ollama_down_raises_a_typed_error(db, beach):
    client = FakeClient([OllamaUnavailable("could not reach Ollama")])
    with pytest.raises(OllamaUnavailable):
        ask("Beach?", db, client)


def test_asking_does_not_change_memories(db, beach):
    before = sorted(db.list_memories(), key=lambda m: m.id)
    client = FakeClient([search(), final("July 6, 2024.", [beach.id])])

    ask("Beach?", db, client)

    assert sorted(db.list_memories(), key=lambda m: m.id) == before


def test_without_an_embed_model_search_is_by_keyword_and_never_embeds(db, beach):
    client = FakeClient([search("ocean"), final("July 6, 2024.", [beach.id])])

    result = ask("Beach?", db, client, embed_model=None)

    assert [m.id for m in result.memories] == [beach.id]
    assert client.embedded == []
    assert "matches words" in client.chats[0]["messages"][0]["content"]
