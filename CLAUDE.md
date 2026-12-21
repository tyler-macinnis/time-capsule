# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Time Capsule is a Windows desktop memory journal, also built as an Android
app: Python 3.14, a Flet UI, and SQLite storage under `%APPDATA%\TimeCapsule`.

## Commands

Run these with the virtualenv's interpreter (`.venv\Scripts\python.exe`).

```powershell
python src/main.py                                   # run the app
python -m pytest                                     # all tests
python -m pytest tests/test_backup.py -k restore     # one file, filtered by name
python -m pytest tests/test_state.py::test_name      # one test
python build_release.py                              # dist/Time Capsule.exe, plus the installer if Inno Setup 6 is installed
python build_release.py apk                          # dist/TimeCapsule-<version>.apk; normally left to the pipeline (locally the first run downloads several GB)
```

There is no linter or formatter configured. Tests import `timecapsule`
directly because `pyproject.toml` puts `src` on the pytest path.

## Architecture

Dependencies point one way: `views` → `state` → `storage`.

- **`storage.py`** owns everything on disk. `Database` wraps one WAL-mode
  SQLite connection; photos are files in `photos/` with JPEG thumbnails in
  `photos/thumbs/`, referenced from the database by file name only. Backup
  and restore live here too. Read the path constants as `storage.APP_DIR`,
  `storage.PHOTOS_DIR`, and so on at call time: the tests redirect them by
  patching the module attributes.
- **`state.py`** — `AppState` is an in-memory cache of memories, categories,
  and settings. Views read from it and change data only through its methods,
  each of which writes through to the database. `update(memory)` persists a
  `Memory` the caller has already mutated in place.
- **`app.py`** — `TimeCapsuleApp` is the shell. `refresh()` rebuilds the
  current tab from scratch, so a tab never updates itself in place: it calls
  the callback it was given and the shell redraws.
- **`views/`** come in two shapes. Tabs are functions,
  `build_*(...) -> ft.Control`, given the state and the callbacks they need.
  Dialogs are classes with an `open()` method, taking `page` first, then only
  what they need: `state`, a value, a callback.
- **`theme.py`** holds the accent and highlight as module globals, read
  through `accent()` and `highlight()` while a view is being built. A color
  change shows up only after `apply_theme()` rebuilds the page theme (the
  chrome reads its colors from it) and `TimeCapsuleApp.refresh()` redraws the
  tab. `accent()` is for fills; text and icons on a surface use
  `ft.Colors.PRIMARY`, which keeps its contrast in both modes. Cards are built
  with `theme.card()`, and dialogs with `theme.alert_dialog()`: it adds the
  phone margin, which Flet 0.85.3 ignores when it is set on the theme.

Rules that span files:

- **Flet is pinned to 0.85.3.** Use its API as the existing views do:
  `ft.run(main)`, `page.show_dialog()` / `page.pop_dialog()` for dialogs and
  snack bars, `page.services` for the file picker.
- **The same code runs on Android.** `TimeCapsuleApp.mobile` picks the phone
  shell (bottom bar), and views read `theme.compact()`
  for sizes that fit a narrow screen. Skip or replace anything a phone lacks
  when `mobile` is set: `page.window`, a subprocess, a path from a save
  dialog. Read "What differs on a phone" in
  [docs/developer-guide.md](docs/developer-guide.md) first.
- **Blocking work runs off the UI thread** from an `async` handler with
  `asyncio.to_thread` (update check, backup). The SQLite
  connection belongs to the UI thread, so worker code opens its own
  `Database`, as `create_backup` does. Restore is the exception: it runs
  synchronously on purpose, so no other handler can touch the closed
  database.
- **Settings are string key/value pairs and are written into backups**, so
  secrets never go in the `settings` table.
- **`VERSION` in `src/timecapsule/__init__.py` is the single source of the
  version**; the build script, the installer, and the release workflow all
  read it from there.

## Tests

- The autouse `temp_storage` fixture in `tests/conftest.py` points every
  storage path at a per-test temp directory, so tests never touch real user
  data and need no network.
- Views are tested headlessly: `tests/test_views.py` builds the control tree
  without a real `ft.Page` and walks it. Add a case there when a view's
  structure changes.

## Workflow

- Work on `feature/<name>`, open the pull request into `develop`, then bring
  `develop` to `main` by pull request (for a release, from a `release/x.y.z`
  branch that adds the version bump), then back-merge `main` into `develop`
  by pull request. Pull requests are merged with merge commits.
- CI (tests plus a build, on Windows) runs only for pushes and pull requests
  to `main`; pull requests also build the Android APK on Linux. A pull request into `develop` gets
  no CI, so run `python -m pytest` before opening one.
- Commit messages follow Conventional Commits (`feat:`, `docs:`, `chore:`).
- User-visible changes go under `## [Unreleased]` in `CHANGELOG.md`.
  Subheadings carry the version (`### Added in 3.6.0`). The release workflow
  publishes that entry verbatim as the release notes.
- To cut a release, follow "Publishing a release" in
  [docs/developer-guide.md](docs/developer-guide.md) in order: the workflow
  refuses to run unless the tag, `VERSION`, and the changelog entry agree.
