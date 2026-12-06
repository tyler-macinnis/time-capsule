# Time Capsule — Developer Guide

How to run, test, build, and release Time Capsule, and how its "Ask your
memories" feature works. For using the app, see the
[user guide](user-guide.md).

Time Capsule runs on Windows and needs Python 3.14.

## Running from source

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src/main.py
```

Dependencies are pinned in [requirements.txt](../requirements.txt). App data
(the SQLite database and the `photos` folder) always lives in
`%APPDATA%\TimeCapsule`, wherever the app runs from.

## Tests

```powershell
python -m pytest
```

The tests need no network or Ollama. CI runs them on every push to `main`
and every pull request into it. The evals for Ask your memories need Ollama
and are run by hand (see [Evaluation](#evaluation)).

## Building

```powershell
python build_release.py
```

This writes the portable executable to `dist/Time Capsule.exe`. If
[Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed, it also
compiles the installer to `dist/TimeCapsule-Setup-<version>.exe` from
[installer/timecapsule.iss](../installer/timecapsule.iss); otherwise that step is
skipped with a notice.

## Branches

- `main` holds released code.
- `develop` collects work for the next release. Make changes on a
  `feature/<name>` branch and open a pull request into `develop`.

## Publishing a release

Releases are built and published by
[.github/workflows/release.yml](../.github/workflows/release.yml). It refuses to
run unless the tag, the app version, and the changelog agree, so follow these
steps in order (replace `x.y.z` with the new version):

1. Create a `release/x.y.z` branch from `develop`.
2. Set `VERSION = "x.y.z"` in
   [src/timecapsule/\_\_init\_\_.py](../src/timecapsule/__init__.py).
3. Move the release notes from `## [Unreleased]` into a new
   `## [x.y.z] - YYYY-MM-DD` entry in [CHANGELOG.md](../CHANGELOG.md). The
   workflow uses this entry, unchanged, as the GitHub release notes.
4. Commit (`chore: release x.y.z`), open a pull request into `main`, and merge
   it once CI passes.
5. Tag the merged `main` and push the tag:

   ```powershell
   git switch main
   git pull
   git tag vx.y.z
   git push origin vx.y.z
   ```

   Or run the **Release** workflow by hand from the GitHub Actions tab and
   enter the version; it creates and pushes the tag for you.
6. Open a pull request from `main` into `develop` so the two branches match
   again.

The workflow then:

- checks the version matches `VERSION` in the app,
- fails if there is no matching `CHANGELOG.md` entry,
- runs the tests,
- builds the portable executable and the installer, and
- publishes a GitHub release with `TimeCapsule-Setup-<version>.exe` and
  `Time.Capsule.<version>.portable.exe` attached.

If a check fails, fix the version or changelog, push, and run the workflow
again (or delete and re-push the tag).

## How "Ask your memories" works

The feature is retrieval-augmented generation with tool calling, running
entirely on the local machine. It talks to [Ollama](https://ollama.com) over
its HTTP API using only the standard library, so it adds no dependencies and
no data leaves the computer.

```text
question
   │
   ▼
chat model (qwen2.5:7b, Ollama /api/chat) ◄──────────────┐
   │ asks for a tool, at most 4 rounds                   │
   ▼                                                     │
read-only tools, every argument validated                │ tool results
   ├─ search_memories(query, k)   cosine similarity over │ (errors are
   │     embeddings stored in SQLite (/api/embed)        │ returned too)
   ├─ list_memories(start_date, end_date, category?)     │
   └─ get_memory(id) ────────────────────────────────────┘
   │
   ▼
final answer as JSON: {"answer": "...", "memory_ids": ["..."]}
   │
   ▼
validation: every cited id must have been returned by a tool in this
conversation; one retry, then "I couldn't find that in your memories."
```

| Step | Where | What it does |
| --- | --- | --- |
| Model client | [src/timecapsule/ai/client.py](../src/timecapsule/ai/client.py) | Calls `/api/embed` and `/api/chat` with timeouts and turns failures into typed errors (not running, model not pulled, timed out) that the dialog shows as plain messages |
| Retrieval | [src/timecapsule/ai/index.py](../src/timecapsule/ai/index.py) | Embeds each memory's title, date, category, and notes into an `embeddings` table; re-embeds only memories whose text hash changed; ranks by cosine similarity in pure Python |
| Tools | [src/timecapsule/ai/tools.py](../src/timecapsule/ai/tools.py) | Three read-only tools; bad arguments come back to the model as an error result so it can correct itself |
| Answering | [src/timecapsule/ai/ask.py](../src/timecapsule/ai/ask.py) | Runs the tool loop, validates the JSON answer and its citations, retries once, and never shows an answer that cites nothing |
| Dialog | [src/timecapsule/views/ask_dialog.py](../src/timecapsule/views/ask_dialog.py) | Runs the request off the UI thread, shows the answer with clickable source memories, and lets the user pick models from those Ollama has installed (`/api/tags`), filtered by capability |

### Evaluation

[evals/run_evals.py](../evals/run_evals.py) loads 30 synthetic memories into a
temporary database and asks 21 questions against the real local models:
specific, date-range, and vague questions, plus four whose correct answer is
"I don't know". Results from the latest run (full table in
[evals/results.md](../evals/results.md)):

| Metric | Result |
| --- | --- |
| Retrieval recall@5 (embedding search alone) | 91% |
| Citation precision (cited memories that are expected) | 96% |
| Answerable questions answered with a correct citation | 100% (17 of 17) |
| Unanswerable questions correctly declined | 100% (4 of 4) |
| Average latency per question (model already loaded) | 7.8 s |

The first run scored 16 of 17 and 3 of 4. It answered "What is my sister's
name?" with the daughter's name, citing a real memory, and it looked for a
birth date with a guessed date range instead of a search. Both were fixed by
one round of changes to the system prompt and tool descriptions; the numbers
above are from the run after that change.

The unit tests (`python -m pytest`) use a fake model client with
deterministic embeddings and scripted replies, so they need no network and
run in CI. The evals need Ollama and both models, so they are run by hand:

```powershell
python evals/run_evals.py
```

### Limitations

- The eval set is small, synthetic, and written by the same person as the
  prompt, and the prompt was tuned once against it. Treat the numbers as a
  regression check, not as a measure of accuracy on real journals.
- Citation checking proves an answer points at memories the model actually
  retrieved. It does not prove the model read them correctly, as the
  "sister" failure above shows.
- With tools available the model often writes its final answer as prose
  instead of JSON (7 of 21 eval questions), which uses up the single retry
  and adds a model call.
- Search ranks every memory in pure Python on each question. That is fine
  for a personal journal of hundreds or a few thousand memories, not for
  much larger collections.
- Semantic search always returns its nearest matches, even when nothing is
  relevant; there is no similarity cutoff.
- Only text is indexed (title, date, category, notes). Photos are not.
- Each question stands alone; there are no follow-up questions.
- Answers take several seconds on a local 7B model, and up to a minute for
  the first question while the model loads.
