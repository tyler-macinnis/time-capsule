<!-- The centered header needs raw HTML, so the file cannot open with a Markdown heading. -->
<!-- markdownlint-disable MD033 MD041 -->
<div align="center">

<img src="res/time.png" alt="Time Capsule icon" width="96">

# Time Capsule

**A memory journal for the moments that matter.**

A photo-rich timeline of any and all events, an "On This Day" greeting at
every launch, and a stats dashboard.

[![Latest release](https://img.shields.io/github/v/release/tyler-macinnis/time-capsule?color=E91E63)](https://github.com/tyler-macinnis/time-capsule/releases/latest)
[![CI](https://github.com/tyler-macinnis/time-capsule/actions/workflows/ci.yml/badge.svg)](https://github.com/tyler-macinnis/time-capsule/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-FFB300)](LICENSE)
![Python 3.14](https://img.shields.io/badge/python-3.14-0288D1?logo=python&logoColor=white)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-546E7A)

[**Download**](https://github.com/tyler-macinnis/time-capsule/releases/latest) ·
[User guide](docs/user-guide.md) ·
[Troubleshooting](docs/troubleshooting.md) ·
[Changelog](CHANGELOG.md)

<img src="docs/images/timeline.png" alt="The timeline: memories grouped by year, with an On This Day banner" width="820">

</div>
<!-- markdownlint-enable MD033 MD041 -->

## Screenshots

| On This Day | Stats |
| :---: | :---: |
| ![A greeting dialog for a memory whose anniversary is today](docs/images/on-this-day.png) | ![Stats: totals, memories by category, upcoming anniversaries](docs/images/stats.png) |
| **Appearance** | **Light mode, your colors** |
| ![The Appearance dialog with sixteen color presets](docs/images/appearance.png) | ![The timeline in light mode with an Ocean accent](docs/images/timeline-light.png) |

## Features

| | | |
| :---: | --- | --- |
| 🕰️ | **Timeline** | Memories grouped by year with notes, categories, photos, "time since", and edit/delete buttons on every card; memories can be dated anywhere — past or future |
| 🖼️ | **Gallery** | Every photo in one grid, with a full-size viewer |
| 📊 | **Stats** | Days of history, memories by category, upcoming anniversaries |
| ✨ | **On This Day** | A surprise greeting when a memory's anniversary is today |
| 💬 | **Ask your memories** | Ask "When did we go to the beach?" and get a short answer that cites the memories it came from, produced on your own computer by a local model |
| 📷 | **Photos** | Attach any number of pictures to a memory; thumbnails are generated automatically |
| 🎨 | **Appearance** | Sixteen color presets or any hex color for both the accent and the highlight, in light, dark, or follow-the-system mode |
| 💾 | **Backup** | One-file backup and restore of everything: a zip with your photos and a readable `backup.json` |
| 🗄️ | **SQLite storage** | All data in a per-user database under `%APPDATA%\TimeCapsule` |
| 🚀 | **Installer & updates** | Per-user Inno Setup installer (no admin) and a built-in update check against GitHub releases |

## How "Ask your memories" works

The feature is retrieval-augmented generation with tool calling, running
entirely on the local machine. It talks to [Ollama](https://ollama.com) over
its HTTP API using only the standard library, so there are no new
dependencies and no data leaves the computer.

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
| Model client | [src/timecapsule/ai/client.py](src/timecapsule/ai/client.py) | Calls `/api/embed` and `/api/chat` with timeouts and turns failures into typed errors (not running, model not pulled, timed out) that the dialog shows as plain messages |
| Retrieval | [src/timecapsule/ai/index.py](src/timecapsule/ai/index.py) | Embeds each memory's title, date, category, and notes into an `embeddings` table; re-embeds only memories whose text hash changed; ranks by cosine similarity in pure Python |
| Tools | [src/timecapsule/ai/tools.py](src/timecapsule/ai/tools.py) | Three read-only tools; bad arguments come back to the model as an error result so it can correct itself |
| Answering | [src/timecapsule/ai/ask.py](src/timecapsule/ai/ask.py) | Runs the tool loop, validates the JSON answer and its citations, retries once, and never shows an answer that cites nothing |
| Dialog | [src/timecapsule/views/ask_dialog.py](src/timecapsule/views/ask_dialog.py) | Runs the request off the UI thread, shows the answer with clickable source memories, and lets the user pick models from those Ollama has installed (`/api/tags`), filtered by capability |

### Evaluation

[evals/run_evals.py](evals/run_evals.py) loads 30 synthetic memories into a
temporary database and asks 21 questions against the real local models:
specific, date-range, and vague questions, plus four whose correct answer is
"I don't know". Results from the latest run (full table in
[evals/results.md](evals/results.md)):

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
run in CI as before. The evals need Ollama and both models, so they are run
by hand:

```bash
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

## Installing (users)

Download and run `TimeCapsule-Setup-<version>.exe` from the
[latest release](https://github.com/tyler-macinnis/time-capsule/releases/latest).
See the [user guide](docs/user-guide.md) for details.

## Setup Instructions

1. **Install Python**  
   Ensure Python is installed on your system. You can download it from [python.org](https://www.python.org/).

2. **Set Up a Virtual Environment**  
   Create a virtual environment with the command:

   ```bash
   python -m venv .venv
   ```

3. **Activate the Virtual Environment**  
   On Windows, activate the virtual environment with:

   ```bash
   .venv\Scripts\activate
   ```

   On Unix or MacOS, use:

   ```bash
   source .venv/bin/activate
   ```

4. **Update Pip**  
   Upgrade pip to the latest version:

   ```bash
   python -m pip install --upgrade pip
   ```

5. **Install Requirements**  
   Install the necessary dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. **Run the Application**

   Start the application with:

   ```bash
   python src/main.py
   ```

## Update Dependencies

Dependencies are pinned in [requirements.txt](requirements.txt). Update versions there as needed.

## Build a Windows Executable

To build a Windows executable (and the installer, if Inno Setup is present), run the
following command from within the virtual environment:

```bash
python build_release.py
```

The portable executable is written to `dist/Time Capsule.exe`. If
[Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed, the installer is
also compiled to `dist/TimeCapsule-Setup-<version>.exe` from
[installer/timecapsule.iss](installer/timecapsule.iss); otherwise that step is
skipped with a notice.

App data (the SQLite database and the `photos/` folder) lives in
`%APPDATA%\TimeCapsule`, regardless of where the executable runs from.

## Publish a Release

Releases are fully automated by [.github/workflows/release.yml](.github/workflows/release.yml).
The workflow refuses to run unless the tag, the app version, and the changelog all
agree, so follow these steps in order (replace `x.y.z` with the new version):

1. Bump `VERSION` in [src/timecapsule/\_\_init\_\_.py](src/timecapsule/__init__.py)
   (e.g. `VERSION = "x.y.z"`).
2. Move the notes for the release from `## [Unreleased]` into a matching
   `## [x.y.z] - YYYY-MM-DD` entry in [CHANGELOG.md](CHANGELOG.md). The workflow
   extracts this entry verbatim as the GitHub release notes.
3. Commit and push those changes to `main`, then confirm CI is green.
4. Tag and push:

   ```bash
   git tag vx.y.z
   git push origin vx.y.z
   ```

   Alternatively, run the **Release** workflow manually from the GitHub Actions
   tab and enter the version (e.g. `x.y.z`); the workflow creates and pushes the
   tag for you.

The workflow then:

- verifies the version is `x.y.z` and matches `VERSION` in the app,
- fails if there is no matching `CHANGELOG.md` entry,
- runs the unit test suite (`python -m pytest`),
- builds the portable executable and the Inno Setup installer, and
- publishes a GitHub Release with `TimeCapsule-Setup-<version>.exe` and
  `Time.Capsule.<version>.portable.exe` attached.

If any check fails, fix the version or changelog, push, and re-run the workflow
(or delete and re-push the tag). Every push to `main` is also tested and
built by [.github/workflows/ci.yml](.github/workflows/ci.yml).
