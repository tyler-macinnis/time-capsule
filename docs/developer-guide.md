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

The tests need no network, Ollama, or Anthropic account. CI runs them on every push to `main`
and every pull request into it. The evals for Ask your memories need Ollama
or an Anthropic sign-in and are run by hand (see [Evaluation](#evaluation)).

## Building

```powershell
python build_release.py
```

This writes the portable executable to `dist/Time Capsule.exe`. If
[Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed, it also
compiles the installer to `dist/TimeCapsule-Setup-<version>.exe` from
[installer/timecapsule.iss](../installer/timecapsule.iss); otherwise that step is
skipped with a notice.

The installer also ships Anthropic's `ant` CLI, which carries out "Sign in
with Anthropic". Before compiling the installer, `fetch_ant()` downloads the
release pinned by `ANT_VERSION` into `dist/ant` and refuses it unless its
SHA-256 equals `ANT_SHA256`. To move to a newer `ant`, change the version and
copy the `windows_amd64` line from that release's `checksums.txt`. The
portable executable does not contain `ant`.

## Building the Android app

The pipeline builds the APK on a Linux runner, so nothing needs installing
on your computer:

- **CI** builds it for every push and pull request to `main`. Download the
  run's **Time-Capsule-android** artifact to try a change on a phone before
  it is released.
- **Release** attaches `TimeCapsule-<version>.apk` to the GitHub release,
  after the Windows files. If the Android job fails, the Windows release is
  already published: fix the cause and re-run that job.
- **Android** builds any branch by hand: **Actions → Android → Run
  workflow**.

All three run [android.yml](../.github/workflows/android.yml), which calls
`python build_release.py apk`. That runs `flet build apk` with the settings
under `[tool.flet]` in [pyproject.toml](../pyproject.toml): the app id, and
the two packages bundled into the APK.

`flet build` packages only `src/`, so the script first copies `res/time.png`
into `src/assets/` (ignored by git). The copy named `icon.png` becomes the
launcher icon. The version comes from `VERSION`, and
`android_build_number()` turns it into the rising number Android compares
when it installs an update.

The same command builds `dist/TimeCapsule-<version>.apk` on your own
computer. The first run downloads Flutter, a JDK, and the Android SDK
(several GB) into your user folder, and asks before it installs the SDK.

### Signing

Android installs an update only over an app signed with the same key. The
pipeline signs with a key kept in two repository secrets. Without them an APK
is signed with a debug key made on the runner: fine to try on a phone, but no
later build installs over it, and uninstalling first deletes the memories on
the phone. The release job refuses to run without the secrets.

Create the key once. Git ignores `*.p12` and `*.pem`, so the files can sit
in the repository's root folder; never put them under `src/` or `res/`,
which are packaged into the apps. The `openssl` that comes with Git is
enough:

```powershell
openssl req -x509 -newkey rsa:4096 -sha256 -days 10000 -noenc -subj "/CN=Time Capsule" -keyout key.pem -out cert.pem
```

```powershell
openssl pkcs12 -export -inkey key.pem -in cert.pem -name timecapsule -keypbe AES-256-CBC -certpbe AES-256-CBC -macalg sha256 -iter 600000 -out timecapsule.p12
```

The second command asks for a password; `-iter` sets how much work each
guess at it costs someone who gets hold of the file. Store the key and that
password as secrets (the second command below asks you to paste the
password), then delete the two `.pem` files:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("$PWD\timecapsule.p12")) | gh secret set ANDROID_KEYSTORE_BASE64 -R tyler-macinnis/time-capsule
```

```powershell
gh secret set ANDROID_KEYSTORE_PASSWORD -R tyler-macinnis/time-capsule
```

```powershell
Remove-Item key.pem, cert.pem
```

Keep `timecapsule.p12` and its password somewhere safe, such as a password
manager. If they are lost, no new version can be installed over the app
already on a phone.

To sign a build made on your own computer, set
`FLET_ANDROID_SIGNING_KEY_STORE` to the path of `timecapsule.p12`,
`FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD` to its password, and
`FLET_ANDROID_SIGNING_KEY_ALIAS` to `timecapsule`.

### What differs on a phone

The same code runs on both. `TimeCapsuleApp.mobile` (from `page.platform`)
chooses the phone shell, and views read `theme.compact()` for sizes that fit
a narrow screen.

- **Navigation** is a bottom bar, and the search box sits under the app bar.
- **Ask your memories is left out.** Ollama does not run on a phone, and
  "Sign in with Anthropic" needs the `ant` CLI, which has no Android build.
  The `anthropic` package is not bundled.
- **Backup** cannot ask Android for a path to write to. It writes the zip in
  the app's folder, hands it to the share sheet, and deletes it.
- **Data** lives in the app's private folder, which Flet names in
  `FLET_APP_STORAGE_DATA`. Android deletes it when the app is uninstalled.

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
- publishes a GitHub release with `TimeCapsule-Setup-<version>.exe` and the
  portable executable attached. The release page lists the portable one as
  `Time.Capsule.<version>.portable.exe`, but that is only a display label:
  the file itself is named `Time.Capsule.exe`, so that is what downloads and
  what appears in its download URL.

A second job then builds the Android app and attaches
`TimeCapsule-<version>.apk` to the same release. It needs the signing
secrets from [Signing](#signing) and stops with a message if they are
missing; the Windows release is already published by then.

If a check fails, fix the version or changelog, push, and run the workflow
again (or delete and re-push the tag).

## How "Ask your memories" works

The feature is retrieval-augmented generation with tool calling. By default
it runs entirely on the local machine: it talks to
[Ollama](https://ollama.com) over its HTTP API using only the standard
library, and no data leaves the computer. Users without Ollama can opt in to
[Claude](#claude-as-the-chat-model) instead.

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
| Dialog | [src/timecapsule/views/ask_dialog.py](../src/timecapsule/views/ask_dialog.py) | Runs the request off the UI thread, shows the answer with clickable source memories, and lets the user pick the provider and models (for Ollama, those installed per `/api/tags`, filtered by capability) |

### Claude as the chat model

[src/timecapsule/ai/claude.py](../src/timecapsule/ai/claude.py) implements
the same `LLMClient` interface with the official `anthropic` package, so the
tool loop, answer validation, and citation checks in `ask.py` are shared.
The dialog picks the client from the `ai_provider` setting (`ollama` or
`claude`). What differs:

- **Search is by keyword.** Anthropic has no embedding model, so `ask()` is
  called with `embed_model=None` and uses `KeywordIndex` in `index.py`: it
  ranks memories by the query words they contain, weighting rare words
  higher. The system prompt tells the model the search matches words.
- **Messages are translated, not shared.** `ask.py` builds Ollama-style
  messages; `_convert()` turns them into Anthropic's (system prompt as a
  parameter, tool calls as `tool_use` blocks, tool results grouped into one
  user message and matched to calls by order).
- **The tool list is sent on every request.** The API rejects a history
  containing tool calls without it, so the final "answer now" turn uses
  `tool_choice: none` plus a JSON schema in `output_config`.
- **Thinking blocks are dropped.** Replaying them requires a request prefix
  that never changes; the loop does not guarantee that, so reasoning is not
  carried between tool rounds.
- **Refusals fall back server-side** (`fallbacks="default"`) on the model
  families that accept it; a refusal that still comes back is shown as a
  message.
- **The only credential is a Console sign-in made from the app.** The SDK
  can use and renew a sign-in but cannot start one, so `sign_in()` runs
  `ant auth login` (the `ant` beside the installed app, or one on `PATH`)
  with `ANTHROPIC_CONFIG_DIR` set to `%APPDATA%\TimeCapsule\anthropic`.
  That keeps the sign-in out of `%APPDATA%\Anthropic`, which other
  Anthropic tools share, and out of the `settings` table, which is written
  into backups. `_call` loads that profile and passes it as
  `anthropic.Anthropic(config=...)`, so the SDK never falls back to
  `ANTHROPIC_API_KEY` or another profile. API keys are not read at all.
- `anthropic` is imported inside the client, so the app starts and Ollama
  works even if the package is missing.

The Claude path has unit tests with the SDK and `ant` stubbed; one test
hands a profile in the documented shape to the real SDK. A real browser
sign-in is not covered by any test. `chat()` keeps running totals of the
input and output tokens Anthropic reports, which the evals turn into tokens
and cost per question.

### Evaluation

[evals/run_evals.py](../evals/run_evals.py) loads 30 synthetic memories into a
temporary database and asks 21 questions against a real model: specific,
date-range, and vague questions, plus four whose correct answer is "I don't
know". Results from the first Ollama run (full table in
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
run in CI. The evals need a real model, so they are run by hand. Each run
writes `evals/results-<provider>-<model>.md` (a `:` in the model name
becomes `-`):

```powershell
python evals/run_evals.py
python evals/run_evals.py --provider claude --input-price <USD> --output-price <USD>
python evals/run_evals.py --provider claude --model claude-haiku-5-5 --input-price <USD> --output-price <USD>
python evals/run_evals.py --compare
```

- **Ollama** (the default) needs Ollama running with both models. `--model`
  picks another chat model; the embedding model stays `nomic-embed-text`.
- **Claude** uses the app's own Anthropic sign-in, made from the model
  settings in Ask your memories; without one the script stops and says so.
  API keys are not accepted. Every question is billed to that account. It
  calls `ask()` with `embed_model=None`, exactly as the app does, so the
  keyword search is what gets measured. `--model` defaults to
  `claude-opus-5-5`.
- **Prices** are per million tokens, from Anthropic's current price list for
  the model, and must be given together. Nothing is hardcoded: without them
  the report gives tokens per question and says cost was not computed.
- **`--compare`** reads every `results-*.md` and writes
  [evals/comparison.md](../evals/comparison.md): one column per run with
  answerable questions answered with a correct citation, unanswerable ones
  correctly declined, citation precision, recall@5 and the index it was
  measured on, average latency, tool rounds, retries, and tokens and cost
  per question, followed by every run's misses. Each results file carries
  its run's data in an HTML comment at the end, which is what `--compare`
  reads.

Recall@5 is measured on the index each provider actually searches with:
`MemoryIndex` (embeddings) for Ollama and `KeywordIndex` for Claude. The two
recall figures compare the search methods, not the chat models. The system
prompt and tool descriptions are the app's own, tuned once against Ollama
(above) and not against Claude.

#### Ollama and Claude compared

From [evals/comparison.md](../evals/comparison.md), all three run on
2026-12-11 with the system prompt and tool descriptions unchanged. Cost uses
Anthropic's list prices on that date (Opus 5.5: $4 input, $20 output; Haiku
5.5: $0.10 input, $0.50 output, per million tokens):

| Metric | Ollama `qwen2.5:7b` | Claude `claude-opus-5-5` | Claude `claude-haiku-5-5` |
| --- | --- | --- | --- |
| Answerable questions answered with a correct citation | 100% (17 of 17) | 94% (16 of 17) | 94% (16 of 17) |
| Unanswerable questions correctly declined | 100% (4 of 4) | 75% (3 of 4) | 75% (3 of 4) |
| Citation precision | 96% | 88% | 92% |
| Retrieval recall@5 | 91% (`MemoryIndex`) | 71% (`KeywordIndex`) | 71% (`KeywordIndex`) |
| Average latency per question | 7.7 s | 3.6 s | 2.6 s |
| Average tool rounds per question | 1.6 | 1.8 | 1.6 |
| Answers that needed the retry | 7 of 21 | 0 of 21 | 0 of 21 |
| Average tokens per question (in / out) | not recorded | 3,840 / 288 | 3,745 / 315 |
| Average cost per question | none (local) | $0.0211 ($0.44 for all 21) | $0.0005 ($0.01 for all 21) |

The misses, as scored:

- **"When did we get a cat?" (both Claude models).** Both answered that
  there is no memory of a cat, but cited the memory about adopting the dog
  as the closest match. An unanswerable question counts as declined only
  when nothing is cited, so both are misses.
- **"When did we have a rough time with the dog?" (Opus).** The memory
  says "Biscuit had knee surgery" and never "dog", so keyword search did
  not find it and Opus said it couldn't find the answer. Embedding search
  finds it, which is the recall gap in the table.
- **"What happened last October?" (Haiku).** With today pinned to
  December 2026, Haiku listed October 2025 instead of October 2026.

Ollama scored higher here, but its prompt was tuned once against this same
set and Claude's was not, so the comparison favors it. One run each; the
numbers move a little between runs.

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
