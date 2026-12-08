"""Semantic index: ranking, incremental embedding, cleanup, schema upgrade."""

from __future__ import annotations

import sqlite3
from array import array
from datetime import date

from fakes import FakeClient

from timecapsule.ai.index import MemoryIndex, cosine, memory_text
from timecapsule.storage import Database


def test_memory_text_covers_title_date_category_and_notes(make_memory):
    text = memory_text(
        make_memory(
            title="Beach day",
            day=date(2024, 7, 6),
            notes="Built a sandcastle",
            category="Adventures",
        )
    )
    for part in ("Beach day", "July", "2024-07-06", "Adventures", "sandcastle"):
        assert part in text


def test_cosine():
    assert cosine(array("f", [1, 0]), array("f", [1, 0])) == 1.0
    assert cosine(array("f", [1, 0]), array("f", [0, 1])) == 0.0
    assert cosine(array("f", [0, 0]), array("f", [1, 1])) == 0.0  # no division by zero


def test_search_ranks_the_closest_memory_first(db, make_memory):
    beach = make_memory(title="Beach day", notes="sand waves ocean swimming")
    db.upsert_memory(beach)
    db.upsert_memory(make_memory(title="Graduation", notes="diploma ceremony gown"))
    db.upsert_memory(make_memory(title="Pizza night", notes="dough oven cheese"))

    results = MemoryIndex(db, FakeClient()).search("swimming in the ocean waves", k=2)

    assert len(results) == 2
    assert results[0][0].id == beach.id
    assert results[0][1] > results[1][1]


def test_search_with_no_memories_returns_nothing(db):
    assert MemoryIndex(db, FakeClient()).search("anything") == []


def test_sync_embeds_only_new_and_edited_memories(db, make_memory):
    client = FakeClient()
    index = MemoryIndex(db, client)
    first, second = make_memory(title="First"), make_memory(title="Second")
    db.upsert_memory(first)
    db.upsert_memory(second)

    assert index.sync() == 2
    assert index.sync() == 0  # nothing changed, nothing embedded

    second.notes = "Now with notes"
    db.upsert_memory(second)
    assert index.sync() == 1
    assert "Now with notes" in client.embedded[-1][0]

    db.upsert_memory(make_memory(title="Third"))
    assert index.sync() == 1
    assert len(db.embeddings()) == 3


def test_changing_the_model_re_embeds_everything(db, make_memory):
    db.upsert_memory(make_memory())
    client = FakeClient()
    MemoryIndex(db, client, "model-a").sync()

    assert MemoryIndex(db, client, "model-b").sync() == 1
    assert [r["model"] for r in db.embeddings()] == ["model-b"]


def test_deleting_a_memory_drops_its_embedding(db, make_memory):
    keep, gone = make_memory(title="Keep"), make_memory(title="Gone")
    db.upsert_memory(keep)
    db.upsert_memory(gone)
    index = MemoryIndex(db, FakeClient())
    index.sync()

    db.delete_memory(gone.id)

    assert [r["memory_id"] for r in db.embeddings()] == [keep.id]
    assert [m.id for m, _ in index.search("gone")] == [keep.id]


def test_database_from_before_embeddings_still_opens(tmp_path):
    """A 3.4 database has no embeddings table; opening it must add one and
    keep the data."""
    path = str(tmp_path / "old.db")
    old = sqlite3.connect(path)
    old.executescript(
        """
        CREATE TABLE memories (id TEXT PRIMARY KEY, title TEXT NOT NULL,
            day TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '');
        CREATE TABLE photos (name TEXT PRIMARY KEY, memory_id TEXT NOT NULL
            REFERENCES memories(id) ON DELETE CASCADE,
            position INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE categories (name TEXT PRIMARY KEY, color TEXT NOT NULL);
        CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO memories (id, title, day) VALUES ('m1', 'Old one', '2020-01-02');
        PRAGMA user_version = 1;
        """
    )
    old.close()

    db = Database(path)
    try:
        assert [m.title for m in db.list_memories()] == ["Old one"]
        assert MemoryIndex(db, FakeClient()).sync() == 1
        assert len(db.embeddings()) == 1
    finally:
        db.close()


def test_keyword_search_ranks_rare_words_above_common_ones(db, make_memory):
    from timecapsule.ai.index import KeywordIndex

    beach = make_memory(title="Beach day", notes="We built sandcastles at the beaches")
    db.upsert_memory(beach)
    # Shares only filler words with the question.
    db.upsert_memory(make_memory(title="Graduation", notes="when we did the ceremony"))
    db.upsert_memory(make_memory(title="Pizza night", notes="dough oven cheese"))

    results = KeywordIndex(db).search("When did we go to the beach ceremony?", k=2)

    # "beach" matched inside "beaches"; both memories have one rare word, and
    # the filler words they share with the question add nothing.
    assert {m.title for m, _ in results} == {"Beach day", "Graduation"}
    assert KeywordIndex(db).search("the beach", k=2) == [(beach, 1.0)]
    assert KeywordIndex(db).search("zeppelin") == []
    assert KeywordIndex(db).search("?!") == []
