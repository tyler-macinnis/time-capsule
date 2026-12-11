"""Evaluate "Ask your memories" against a real model: a local Ollama, or
Claude through the app's Anthropic sign-in.

Run from the repository root:

    python evals/run_evals.py                      # Ollama, qwen2.5:7b
    python evals/run_evals.py --provider claude    # Claude, claude-opus-5-5
    python evals/run_evals.py --compare            # comparison.md from the runs

Loads demo_memories.json into a temporary database, asks every question in
questions.json, and writes results-<provider>-<model>.md. Ollama needs both
models pulled; Claude needs a sign-in made in the app and is billed to that
account. Run by hand, not in CI.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import tempfile
import uuid
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from timecapsule.ai.ask import ask
from timecapsule.ai.claude import DEFAULT_CLAUDE_MODEL, ClaudeClient, signed_in
from timecapsule.ai.client import (
    DEFAULT_CHAT_MODEL,
    DEFAULT_EMBED_MODEL,
    AIError,
    OllamaClient,
)
from timecapsule.ai.index import KeywordIndex, MemoryIndex
from timecapsule.models import Memory
from timecapsule.storage import Database

TOP_K = 5
TYPES = ("specific", "date_range", "vague", "unanswerable")
DEFAULT_MODELS = {"ollama": DEFAULT_CHAT_MODEL, "claude": DEFAULT_CLAUDE_MODEL}
NOT_SIGNED_IN = (
    "Not signed in to Anthropic. In Time Capsule, open Ask your memories, then "
    "the model settings (the sliders button), set Answer with to Claude and "
    "click Sign in with Anthropic. Then run this again."
)
DATA_MARK = "<!-- eval-data "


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


def run(provider: str, model: str) -> tuple[list[dict], dict]:
    spec = load("questions.json")
    today = date.fromisoformat(spec["today"])
    demo_ids = {real_id(m["id"]): m["id"] for m in load("demo_memories.json")}
    client = ClaudeClient() if provider == "claude" else OllamaClient()
    meta = {
        "provider": provider,
        "model": model,
        "date": date.today().isoformat(),
        "today": spec["today"],
        "memories": len(demo_ids),
    }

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
            if provider == "claude":
                # As the app calls it: no embedding model, so ask() searches
                # by keyword and recall is measured on that same index.
                embed_model = None
                index = KeywordIndex(db)
                meta["index"] = "KeywordIndex (keyword search)"
            else:
                embed_model = DEFAULT_EMBED_MODEL
                index = MemoryIndex(db, client, embed_model)
                index.sync()
                meta["index"] = f"MemoryIndex (embedding search, {embed_model})"
                # Load the chat model first so its start-up is not counted as latency.
                client.chat(model, [{"role": "user", "content": "Hello"}])

            rows = []
            for q in spec["questions"]:
                expected = set(q["expected"])
                retrieved = {
                    demo_ids[m.id] for m, _ in index.search(q["question"], TOP_K)
                }
                counted = isinstance(client, ClaudeClient)
                tokens_before = (
                    (client.input_tokens, client.output_tokens) if counted else (0, 0)
                )
                result = ask(
                    q["question"],
                    db,
                    client,
                    chat_model=model,
                    embed_model=embed_model,
                    today=today,
                )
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
                        # Ollama reports no usage to the client: None, not 0.
                        "input_tokens": client.input_tokens - tokens_before[0]
                        if counted
                        else None,
                        "output_tokens": client.output_tokens - tokens_before[1]
                        if counted
                        else None,
                    }
                )
                print(
                    f"{q['id']} {'ok ' if rows[-1]['ok'] else 'MISS'} "
                    f"{result.seconds:5.1f}s  {q['question']}"
                )
        finally:
            db.close()

    return rows, meta


def cost(row: dict, meta: dict) -> float | None:
    """US dollars for one question, or None without both prices."""
    if meta.get("input_price") is None or row["input_tokens"] is None:
        return None
    return (
        row["input_tokens"] * meta["input_price"]
        + row["output_tokens"] * meta["output_price"]
    ) / 1_000_000


def summarize(rows: list[dict], meta: dict) -> dict[str, str]:
    answerable = [r for r in rows if r["expected"]]
    unanswerable = [r for r in rows if not r["expected"]]
    cited = sum(len(r["cited"]) for r in answerable)
    correct = sum(r["correct_cited"] for r in answerable)

    def pct(value: float) -> str:
        return f"{value:.0%}"

    def share(group: list[dict]) -> str:
        ok = sum(r["ok"] for r in group)
        return f"{pct(ok / len(group))} ({ok} of {len(group)})" if group else "–"

    if meta["provider"] == "ollama":
        tokens, money = "not recorded (local)", "none (local)"
    else:
        tokens = (
            f"{mean([r['input_tokens'] for r in rows]):,.0f} in / "
            f"{mean([r['output_tokens'] for r in rows]):,.0f} out"
        )
        costs = [cost(r, meta) for r in rows]
        money = (
            "not computed (no prices given)"
            if None in costs
            else f"${mean(costs):.4f} (${sum(costs):.2f} in all)"
        )
    return {
        "questions": str(len(rows)),
        "recall": pct(mean([r["recall"] for r in answerable])) if answerable else "–",
        "precision": pct(correct / cited) if cited else "–",
        "answered": share(answerable),
        "idk": share(unanswerable),
        "latency": f"{mean([r['seconds'] for r in rows]):.1f} s",
        "rounds": f"{mean([r['rounds'] for r in rows]):.1f}",
        "retries": f"{sum(r['retried'] for r in rows)} of {len(rows)}",
        "tokens": tokens,
        "cost": money,
    }


def describe(meta: dict) -> str:
    if meta["provider"] == "claude":
        return (
            f"chat model `{meta['model']}` through the Anthropic API, searching by "
            "keyword as the app does for Claude"
        )
    return (
        f"chat model `{meta['model']}` and embedding model `{DEFAULT_EMBED_MODEL}`, "
        "both served locally by Ollama"
    )


def tokens_cell(row: dict, meta: dict) -> str:
    if row["input_tokens"] is None:
        return "–"
    amount = cost(row, meta)
    money = "" if amount is None else f" (${amount:.4f})"
    return f"{row['input_tokens']:,} / {row['output_tokens']:,}{money}"


def report(rows: list[dict], meta: dict) -> str:
    total = summarize(rows, meta)
    prices = (
        f"Cost uses ${meta['input_price']:g} per million input tokens and "
        f"${meta['output_price']:g} per million output tokens, as given on the "
        "command line."
        if meta.get("input_price") is not None
        else "No prices were given, so cost was not computed."
        if meta["provider"] == "claude"
        else ""
    )
    lines = [
        "# Ask your memories: evaluation results",
        "",
        f"Run on {meta['date']} with {describe(meta)}: {len(rows)} questions over "
        f"{meta['memories']} synthetic memories, with \"today\" pinned to "
        f"{meta['today']}. {prices}".rstrip(),
        "",
        "## Summary",
        "",
        "| Metric | Result |",
        "| --- | --- |",
        f"| Retrieval recall@{TOP_K}, {meta['index']} alone | {total['recall']} |",
        f"| Citation precision (cited memories that are expected) | {total['precision']} |",
        f"| Answerable questions answered with a correct citation | {total['answered']} |",
        f"| Unanswerable questions correctly declined | {total['idk']} |",
        f"| Average latency per question | {total['latency']} |",
        f"| Average tool rounds per question | {total['rounds']} |",
        f"| Answers that needed the retry | {total['retries']} |",
        f"| Average tokens per question | {total['tokens']} |",
        f"| Average cost per question | {total['cost']} |",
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
        s = summarize(group, meta)
        correct = s["idk"] if kind == "unanswerable" else s["answered"]
        lines.append(
            f"| {kind} | {s['questions']} | {s['recall']} | {s['precision']} "
            f"| {correct} | {s['latency']} |"
        )
    lines += [
        "",
        "## Every question",
        "",
        "| # | Type | Question | Expected | Cited | OK | Tool rounds | Seconds "
        "| Tokens in / out | Answer |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {r['id']} | {r['type']} | {cell(r['question'])} "
            f"| {', '.join(r['expected']) or '(none)'} "
            f"| {', '.join(r['cited']) or '(none)'} "
            f"| {'yes' if r['ok'] else 'no'} "
            f"| {r['rounds']}{' + retry' if r['retried'] else ''} "
            f"| {r['seconds']:.1f} | {tokens_cell(r, meta)} | {cell(r['answer'])} |"
        )
    lines += [
        "",
        "## How to read this",
        "",
        f"- **Recall@{TOP_K}** is measured on the search index alone, the one",
        f"  `ask()` used: the share of expected memories among the top {TOP_K}",
        "  results for the raw question. Date questions score low here by",
        "  design; the model answers those with the `list_memories` tool instead.",
        "- **Citation precision** counts, over answerable questions, how many of",
        "  the cited memories are ones the question expects.",
        "- A question is **OK** when at least one expected memory is cited, or,",
        "  for an unanswerable question, when nothing is cited and the answer is",
        "  the fixed not-found sentence.",
        "- **Latency** for Ollama is measured with the model already loaded; for",
        "  Claude it includes the round trips to the API.",
        "",
        # The run's data, for --compare. ">" only occurs inside JSON strings,
        # so escaping it keeps "-->" in an answer from ending the comment.
        DATA_MARK
        + json.dumps({"meta": meta, "rows": rows}).replace(">", "\\u003e")
        + " -->",
        "",
    ]
    return "\n".join(lines)


def compare() -> str:
    runs = []
    for path in sorted(glob.glob(os.path.join(HERE, "results-*.md"))):
        with open(path, encoding="utf-8") as fh:
            found = re.search(re.escape(DATA_MARK) + r"(.*) -->", fh.read())
        if found:
            data = json.loads(found.group(1))
            runs.append((data["meta"], data["rows"]))
    if not runs:
        raise SystemExit("No evals/results-*.md files yet: run an eval first.")

    names = [f"{m['provider'].capitalize()} `{m['model']}`" for m, _ in runs]
    sums = [summarize(rows, meta) for meta, rows in runs]
    metrics = [
        ("Answerable questions answered with a correct citation", "answered"),
        ("Unanswerable questions correctly declined", "idk"),
        ("Citation precision", "precision"),
        (f"Retrieval recall@{TOP_K}", "recall"),
        ("Average latency per question", "latency"),
        ("Average tool rounds per question", "rounds"),
        ("Answers that needed the retry", "retries"),
        ("Average tokens per question (in / out)", "tokens"),
        ("Average cost per question", "cost"),
    ]
    lines = [
        "# Ask your memories: Ollama and Claude compared",
        "",
        "The same questions over the same synthetic memories, through the same",
        "tool loop and citation checks. Built by `python evals/run_evals.py",
        "--compare` from the `results-*.md` files beside this one.",
        "",
        "| Metric | " + " | ".join(names) + " |",
        "| --- |" + " --- |" * len(runs),
    ]
    for label, key in metrics:
        lines.append(f"| {label} | " + " | ".join(s[key] for s in sums) + " |")
    lines += [
        f"| Search index for recall@{TOP_K} | "
        + " | ".join(m["index"] for m, _ in runs)
        + " |",
        "| Run on | " + " | ".join(m["date"] for m, _ in runs) + " |",
        "",
        "Recall is measured on the index each provider actually searches with, so",
        "the two figures compare the two search methods, not the chat models.",
        "Cost appears only for runs given `--input-price` and `--output-price`.",
        "",
        "## Misses",
        "",
    ]
    for name, (meta, rows) in zip(names, runs):
        misses = [r for r in rows if not r["ok"]]
        lines += [f"### {name}", ""]
        if not misses:
            lines += ["None.", ""]
            continue
        lines += ["| # | Question | Expected | Cited | Answer |", "| --- | --- | --- | --- | --- |"]
        lines += [
            f"| {r['id']} | {cell(r['question'])} "
            f"| {', '.join(r['expected']) or '(none)'} "
            f"| {', '.join(r['cited']) or '(none)'} | {cell(r['answer'])} |"
            for r in misses
        ]
        lines.append("")
    return "\n".join(lines)


def write(name: str, text: str) -> None:
    with open(os.path.join(HERE, name), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"Wrote evals/{name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate Ask your memories against Ollama or Claude."
    )
    parser.add_argument("--provider", choices=sorted(DEFAULT_MODELS), default="ollama")
    parser.add_argument(
        "--model",
        help=f"chat model (default: {DEFAULT_CHAT_MODEL} for Ollama, "
        f"{DEFAULT_CLAUDE_MODEL} for Claude)",
    )
    parser.add_argument(
        "--input-price", type=float, metavar="USD", help="price per million input tokens"
    )
    parser.add_argument(
        "--output-price", type=float, metavar="USD", help="price per million output tokens"
    )
    parser.add_argument(
        "--compare",
        action="store_true",
        help="build evals/comparison.md from the results-*.md files, and run nothing",
    )
    args = parser.parse_args()

    if args.compare:
        write("comparison.md", compare())
        return
    if (args.input_price is None) != (args.output_price is None):
        parser.error("give both --input-price and --output-price, or neither")
    if args.input_price is not None and args.provider == "ollama":
        parser.error("prices apply only to --provider claude")
    if args.provider == "claude" and not signed_in():
        raise SystemExit(NOT_SIGNED_IN)

    model = args.model or DEFAULT_MODELS[args.provider]
    try:
        rows, meta = run(args.provider, model)
    except AIError as exc:
        if args.provider == "claude":
            raise SystemExit(f"Claude problem: {exc}")
        raise SystemExit(f"Ollama problem: {exc}. Is it running with both models?")
    meta.update(input_price=args.input_price, output_price=args.output_price)
    # ":" in Ollama model names is not allowed in a Windows file name.
    write(f"results-{args.provider}-{re.sub(r'[^\w.-]', '-', model)}.md", report(rows, meta))


if __name__ == "__main__":
    main()
