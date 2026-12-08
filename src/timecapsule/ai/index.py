"""Semantic search over memories: embeddings cached in SQLite, cosine ranking."""

from __future__ import annotations

import hashlib
import math
import re
from array import array

from ..models import Memory
from ..storage import Database
from .client import DEFAULT_EMBED_MODEL, LLMClient

EMBED_BATCH = 32


def memory_text(memory: Memory) -> str:
    """The text that represents a memory in the index."""
    return (
        f"{memory.title}\n"
        f"Date: {memory.day.strftime('%A, %B %d, %Y')} ({memory.day.isoformat()})\n"
        f"Category: {memory.category or 'none'}\n"
        f"{memory.notes}"
    )


def cosine(a: array, b: array) -> float:
    norm = math.sqrt(math.sumprod(a, a) * math.sumprod(b, b))
    return math.sumprod(a, b) / norm if norm else 0.0


def _pack(vector: list[float]) -> bytes:
    return array("f", vector).tobytes()


def _unpack(blob: bytes) -> array:
    vector = array("f")
    vector.frombytes(blob)
    return vector


class MemoryIndex:
    def __init__(
        self, db: Database, client: LLMClient, model: str = DEFAULT_EMBED_MODEL
    ) -> None:
        self.db = db
        self.client = client
        self.model = model
        # nomic-embed-text is trained with task prefixes; other models get none.
        nomic = model.startswith("nomic-embed-text")
        self._doc_prefix = "search_document: " if nomic else ""
        self._query_prefix = "search_query: " if nomic else ""

    def sync(self) -> int:
        """Embed memories that are new, edited, or indexed with another model.

        Returns how many were embedded.
        """
        stored = {
            r["memory_id"]: (r["model"], r["text_hash"]) for r in self.db.embeddings()
        }
        stale: list[tuple[str, str, str]] = []  # (memory_id, text, text_hash)
        for memory in self.db.list_memories():
            text = self._doc_prefix + memory_text(memory)
            text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if stored.get(memory.id) != (self.model, text_hash):
                stale.append((memory.id, text, text_hash))
        for start in range(0, len(stale), EMBED_BATCH):
            batch = stale[start : start + EMBED_BATCH]
            vectors = self.client.embed(self.model, [text for _, text, _ in batch])
            self.db.put_embeddings(
                [
                    (memory_id, self.model, text_hash, _pack(vector))
                    for (memory_id, _, text_hash), vector in zip(batch, vectors)
                ]
            )
        return len(stale)

    def search(self, query: str, k: int = 5) -> list[tuple[Memory, float]]:
        """The k memories most similar to the query, best first, with scores."""
        self.sync()
        memories = {m.id: m for m in self.db.list_memories()}
        if not memories:
            return []
        query_vector = array(
            "f", self.client.embed(self.model, [self._query_prefix + query])[0]
        )
        scored = [
            (memories[r["memory_id"]], cosine(query_vector, _unpack(r["vector"])))
            for r in self.db.embeddings()
            if r["memory_id"] in memories
        ]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:k]


# Question words that say nothing about which memory is wanted. In a small
# journal they are rare enough to outrank the word that matters.
_FILLER = frozenset({
    "a", "an", "and", "are", "did", "do", "does", "for", "go", "how", "i",
    "in", "is", "my", "of", "on", "our", "the", "to", "was", "we", "went",
    "were", "what", "when", "where", "which", "who", "why", "with",
})


class KeywordIndex:
    """Word-match search, for chat providers with no embedding model (Claude)."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def search(self, query: str, k: int = 5) -> list[tuple[Memory, float]]:
        """The k memories that contain the query's words, best first, with scores."""
        memories = self.db.list_memories()
        texts = [memory_text(m).lower() for m in memories]
        scores = [0.0] * len(memories)
        for word in set(re.findall(r"\w+", query.lower())) - _FILLER:
            # Substring match, so "beach" also finds "beaches".
            found = [i for i, text in enumerate(texts) if word in text]
            for i in found:
                scores[i] += 1 / len(found)  # rare words count for more than "the"
        scored = [(m, s) for m, s in zip(memories, scores) if s]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:k]
