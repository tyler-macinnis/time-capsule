# Time Capsule — Developer Guide

How to run, test, build, and release Time Capsule, and how its "Ask your
memories" feature works. For using the app, see the
[user guide](user-guide.md).

Time Capsule is a Windows desktop app, also built for Android, and needs
Python 3.14.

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
with Anthropic"; the portable executable does not. The build downloads the
version pinned in `build_release.py` and refuses it unless its SHA-256
matches. The comment above `ANT_VERSION` says how to move to a newer one.

## Building the Android app

The pipeline builds the APK on a Linux runner, so nothing needs installing
on your computer:

- **CI** builds it for every pull request into `main`. Download the run's
  **Time-Capsule-android** artifact to try a change on a phone before it is
  released.
- **Release** attaches `TimeCapsule-<version>.apk` to the GitHub release,
  after the Windows files. If the Android job fails, the Windows release is
  already published: fix the cause and re-run that job.
- **Android** builds any branch by hand: **Actions → Android → Run
  workflow**.

All three run `python build_release.py apk`, which reads the settings under
`[tool.flet]` in [pyproject.toml](../pyproject.toml). The same command builds
`dist/TimeCapsule-<version>.apk` on your own computer; the first run
downloads Flutter, a JDK, and the Android SDK (several GB).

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

The second command asks for a password. Store the key and that password as
secrets (the second command below asks you to paste the password), then
delete the two `.pem` files:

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

## Publishing a release

Work reaches `main` the same way every time: `feature/<name>` branches merge
into `develop` by pull request, and `develop` goes to `main` by pull request.
For a release, that pull request comes from a `release/x.y.z` branch, which
adds the version bump.

Releases are built and published by
[.github/workflows/release.yml](../.github/workflows/release.yml) when a
version tag is pushed. It refuses to run unless the tag, the app version, and
the changelog agree, so follow these steps in order (replace `x.y.z` with the
new version):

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

6. Open a pull request from `main` into `develop` so the two branches match
   again.

The workflow runs the tests, builds the executable and the installer, and
publishes the release with both attached; a second job then attaches the
APK. If a check fails, fix the version or changelog, then delete the tag and
push it again on the fixed commit.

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
the same `LLMClient` interface with the official `anthropic` package,
translating the loop's Ollama-style messages, so the tool loop, answer
validation, and citation checks in `ask.py` are shared. The dialog picks the
client from the `ai_provider` setting (`ollama` or `claude`). What differs:

- **Search is by keyword.** Anthropic has no embedding model, so `ask()` is
  called with `embed_model=None` and uses `KeywordIndex` in `index.py`: it
  ranks memories by the query words they contain, weighting rare words
  higher. The system prompt tells the model the search matches words.
- **The only credential is a Console sign-in made from the app.** The SDK
  can use and renew a sign-in but cannot start one, so `sign_in()` runs
  `ant auth login` (the `ant` beside the installed app, or one on `PATH`)
  with `ANTHROPIC_CONFIG_DIR` set to `%APPDATA%\TimeCapsule\anthropic`.
  That keeps the sign-in out of `%APPDATA%\Anthropic`, which other
  Anthropic tools share, and out of the `settings` table, which is written
  into backups. The client passes that profile to the SDK as its only
  credential, so `ANTHROPIC_API_KEY` and other profiles are never read.
- `anthropic` is imported inside the client, so the app starts and Ollama
  works even if the package is missing.

The Claude path has unit tests with the SDK and `ant` stubbed. A real
browser sign-in is not covered by any test.

### Evaluation

[evals/run_evals.py](../evals/run_evals.py) loads 30 synthetic memories into a
temporary database and asks 21 questions against a real model: specific,
date-range, and vague questions, plus four whose correct answer is "I don't
know". The unit tests use a fake model client instead, so they need no
network; the evals need a real model, so they are run by hand. Each run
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
  Every question is billed to that account. `--model` defaults to
  `claude-opus-5-5`.
- **Prices** are per million tokens, from Anthropic's current price list for
  the model, and must be given together. Without them the report gives
  tokens per question and says cost was not computed.
- **`--compare`** writes [evals/comparison.md](../evals/comparison.md) from
  every `results-*.md`: one column per run, followed by every run's misses.

The latest results are in [evals/comparison.md](../evals/comparison.md).
When reading them: recall@5 is measured on the index each provider actually
searches with (`MemoryIndex` for Ollama, `KeywordIndex` for Claude), so the
two recall figures compare search methods, not chat models. The system
prompt and tool descriptions were tuned once against Ollama on this set and
not against Claude, which favors Ollama.

### Limitations

- The eval set is small, synthetic, and written by the same person as the
  prompt, and the prompt was tuned once against it. Treat the numbers as a
  regression check, not as a measure of accuracy on real journals.
- Citation checking proves an answer points at memories the model actually
  retrieved. It does not prove the model read them correctly: a model can
  cite the right memory and still name the wrong person in it.
- With tools available, a local model often writes its final answer as prose
  instead of JSON, which uses up the single retry and adds a model call.
- Search ranks every memory in pure Python on each question. That is fine
  for a personal journal of hundreds or a few thousand memories, not for
  much larger collections.
- Semantic search always returns its nearest matches, even when nothing is
  relevant; there is no similarity cutoff.
- Only text is indexed (title, date, category, notes). Photos are not.
- Each question stands alone; there are no follow-up questions.
- Answers take several seconds on a local 7B model, and up to a minute for
  the first question while the model loads.
