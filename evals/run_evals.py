"""Evaluate "Ask your memories" against a real local Ollama.

Run from the repository root:

    python evals/run_evals.py

Loads demo_memories.json into a temporary database, asks every question in
questions.json, and writes results.md. Needs Ollama running with both models
pulled, so it is run by hand and is not part of CI.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import uuid
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from timecapsule.ai.ask import ask
from timecapsule.ai.client import (
    DEFAULT_CHAT_MODEL,
    DEFAULT_EMBED_MODEL,
    AIError,
    OllamaClient,
)
from timecapsule.ai.index import MemoryIndex
from timecapsule.models import Memory
from timecapsule.storage import Database

TOP_K = 5
TYPES = ("specific", "date_range", "vague", "unanswerable")


def load(name: str):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return json.load(fh)


def real_id(demo_id: str) -> str:
    """The app's ids are 32 hex characters; test the model on that shape,
    not on short ids that are easier to copy."""
    return uuid.uuid5(uuid.NAMESPACE_URL, demo_id).hex


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def run() -> str:
    spec = load("questions.json")
    today = date.fromisoformat(spec["today"])
    demo_ids = {real_id(m["id"]): m["id"] for m in load("demo_memories.json")}
    client = OllamaClient()

    with tempfile.TemporaryDirectory() as tmp:
        db = Database(os.path.join(tmp, "eval.db"))
        try:
            for m in load("demo_memories.json"):
                db.upsert_memory(
                    Memory(
                        id=real_id(m["id"]),
                        title=m["title"],
                        day=date.fromisoformat(m["day"]),
                        notes=m["notes"],
                        category=m["category"],
                    )
                )
            index = MemoryIndex(db, client, DEFAULT_EMBED_MODEL)
            index.sync()
            # Load the chat model first so its start-up is not counted as latency.
            client.chat(DEFAULT_CHAT_MODEL, [{"role": "user", "content": "Hello"}])

            rows = []
            for q in spec["questions"]:
                expected = set(q["expected"])
                retrieved = {
                    demo_ids[m.id] for m, _ in index.search(q["question"], TOP_K)
                }
                result = ask(q["question"], db, client, today=today)
                cited = [demo_ids[m.id] for m in result.memories]
                rows.append(
                    {
                        **q,
                        "recall": len(expected & retrieved) / len(expected)
                        if expected
                        else None,
                        "cited": cited,
                        "correct_cited": len(expected & set(cited)),
                        "ok": bool(expected & set(cited)) if expected else not cited,
                        "answer": result.answer,
                        "seconds": result.seconds,
                        "rounds": result.tool_rounds,
                        "retried": result.retried,
                    }
                )
                print(
                    f"{q['id']} {'ok ' if rows[-1]['ok'] else 'MISS'} "
                    f"{result.seconds:5.1f}s  {q['question']}"
                )
        finally:
            db.close()

    return report(rows, spec["today"], len(demo_ids))


def summarize(rows: list[dict]) -> dict[str, str]:
    answerable = [r for r in rows if r["expected"]]
    unanswerable = [r for r in rows if not r["expected"]]
    cited = sum(len(r["cited"]) for r in answerable)
    correct = sum(r["correct_cited"] for r in answerable)

    def pct(value: float) -> str:
        return f"{value:.0%}"

    return {
        "questions": str(len(rows)),
        "recall": pct(mean([r["recall"] for r in answerable])) if answerable else "–",
        "precision": pct(correct / cited) if cited else "–",
        "answered": pct(mean([r["ok"] for r in answerable])) if answerable else "–",
        "idk": pct(mean([r["ok"] for r in unanswerable])) if unanswerable else "–",
        "latency": f"{mean([r['seconds'] for r in rows]):.1f} s",
    }


def report(rows: list[dict], today: str, memory_count: int) -> str:
    total = summarize(rows)
    lines = [
        "# Ask your memories: evaluation results",
        "",
        (f"Run on {date.today().isoformat()} with chat model `{DEFAULT_CHAT_MODEL}` "
        "and embedding model"),
        (f"`{DEFAULT_EMBED_MODEL}`, both served locally by Ollama: {len(rows)} "
        f"questions over {memory_count}"),
        f'synthetic memories, with "today" pinned to {today}.',
        "",
        "## Summary",
        "",
        "| Metric | Result |",
        "| --- | --- |",
        f"| Retrieval recall@{TOP_K} (embedding search alone) | {total['recall']} |",
        f"| Citation precision (cited memories that are expected) | {total['precision']} |",
        f"| Answerable questions answered with a correct citation | {total['answered']} |",
        f"| Unanswerable questions correctly declined | {total['idk']} |",
        f"| Average latency per question (model already loaded) | {total['latency']} |",
        "",
        "## By question type",
        "",
        f"| Type | Questions | Recall@{TOP_K} | Citation precision | Correct | Avg latency |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for kind in TYPES:
        group = [r for r in rows if r["type"] == kind]
        if not group:
            continue
        s = summarize(group)
        correct = s["idk"] if kind == "unanswerable" else s["answered"]
        lines.append(
            f"| {kind} | {s['questions']} | {s['recall']} | {s['precision']} "
            f"| {correct} | {s['latency']} |"
        )
    lines += [
        "",
        "## Every question",
        "",
        "| # | Type | Question | Expected | Cited | OK | Tool rounds | Seconds | Answer |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {r['id']} | {r['type']} | {cell(r['question'])} "
            f"| {', '.join(r['expected']) or '(none)'} "
            f"| {', '.join(r['cited']) or '(none)'} "
            f"| {'yes' if r['ok'] else 'no'} "
            f"| {r['rounds']}{' + retry' if r['retried'] else ''} "
            f"| {r['seconds']:.1f} | {cell(r['answer'])} |"
        )
    lines += [
        "",
        "## How to read this",
        "",
        f"- **Recall@{TOP_K}** is measured on the embedding search alone: the share of",
        f"  expected memories among the top {TOP_K} results for the raw question.",
        "  Date questions score low here by design; the model answers those with",
        "  the `list_memories` tool instead.",
        "- **Citation precision** counts, over answerable questions, how many of",
        "  the cited memories are ones the question expects.",
        "- A question is **OK** when at least one expected memory is cited, or,",
        "  for an unanswerable question, when nothing is cited and the answer is",
        "  the fixed not-found sentence.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    try:
        text = run()
    except AIError as exc:
        raise SystemExit(f"Ollama problem: {exc}. Is it running with both models?")
    with open(os.path.join(HERE, "results.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print("Wrote evals/results.md")
