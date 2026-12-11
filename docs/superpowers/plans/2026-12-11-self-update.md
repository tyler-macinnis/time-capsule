# Self-update Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The app downloads and installs its own updates on Windows (installer and portable) and hands Android the APK's direct link.

**Architecture:** `updates.py` gains the platform-free pieces (fetch release JSON, pick asset, download with checksum, portable swap); `app.py` picks the path for the install type and drives the dialog. The installer gets a silent-relaunch `[Run]` entry.

**Tech Stack:** Python 3.14 stdlib (`urllib`, `hashlib`, `subprocess`), Flet 0.85.3, Inno Setup 6.

**Spec:** `docs/superpowers/specs/2026-12-11-self-update-design.md`

## Global Constraints

- Asset names as `release.yml` uploads them: `TimeCapsule-Setup-<v>.exe`, `Time.Capsule.<v>.portable.exe`, `TimeCapsule-<v>.apk` (`<v>` without `v`). The portable one is the asset's label; its name is `Time.Capsule.exe`.
- Never run a file whose SHA-256 doesn't equal the asset's `digest` (`"sha256:<hex>"`); missing digest = mismatch.
- No new dependencies, no new Android permissions.
- Blocking I/O off the UI thread via `asyncio.to_thread`.
- Changelog under `## [Unreleased]` as `### Added in 3.12.0`. Do not bump `VERSION`.

## Review Focus

- Download cut off mid-way → partial file deleted, nothing launched (Task 1 test `test_download_bad_digest_deletes`).
- Leftover `<exe>.old` from a previous update → swap still succeeds (Task 1 test `test_swap_portable_replaces_old`).
- Release without the expected asset (e.g. APK job failed) → falls back to the releases page (Task 1 test `test_find_asset_missing`).
- Running from source → never tries to install (Task 1 test `test_install_kind`).
- Portable exe in a read-only folder → snack + releases page, app keeps running (handled in Task 2 by catching `OSError`).

---

### Task 1: Update primitives in `updates.py`

**Files:**
- Modify: `src/timecapsule/updates.py`
- Test: `tests/test_updates.py`

**Interfaces:**
- Produces:
  - `fetch_latest_release(timeout: float = 5.0) -> dict | None` (replaces `fetch_latest_version`; `None` unless `tag_name` parses)
  - `find_asset(release: dict, kind: str) -> dict | None`, kind ∈ `"installer" | "portable" | "android"`
  - `install_kind(executable: str = sys.executable, frozen: bool = getattr(sys, "frozen", False)) -> str` → `"dev" | "installed" | "portable"` (installed = `unins000.exe` beside the exe)
  - `async download(asset: dict, dest: str, on_progress: Callable[[float], None]) -> bool` — reads `browser_download_url` in 1 MiB chunks via `asyncio.to_thread`, calls `on_progress(fraction)`; returns False and deletes `dest` when the digest doesn't match. Network errors raise `OSError`.
  - `swap_portable(new_path: str, exe_path: str) -> None` — `exe` → `exe.old` (replacing any old one), `new` → `exe`.
  - `remove_old_exe(exe_path: str = sys.executable) -> None` — deletes `exe.old`, ignores errors.
  - `launch_installer(path: str) -> None` — detached `Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"])`.

- [ ] **Step 1: Write failing tests** `test_find_asset` (each kind finds its name for tag `v3.12.0`), `test_find_asset_missing` (returns None), `test_install_kind` (dev when not frozen; installed with `unins000.exe` in tmp dir; portable without), `test_download_good_digest` / `test_download_bad_digest_deletes` (monkeypatch `urllib.request.urlopen` with an `io.BytesIO`; bad digest → False and file gone), `test_swap_portable_replaces_old`, `test_remove_old_exe`.
- [ ] **Step 2: Run** `python -m pytest tests/test_updates.py` → FAIL (names missing).
- [ ] **Step 3: Implement** the interfaces above.
- [ ] **Step 4: Run** `python -m pytest tests/test_updates.py` → PASS.
- [ ] **Step 5: Commit** `feat: add self-update primitives`.

### Task 2: Wire into the app and installer

**Files:**
- Modify: `src/timecapsule/app.py` (update section, `__init__`)
- Modify: `installer/timecapsule.iss` (`[Run]`)
- Modify: `.github/workflows/release.yml` (comment on asset names)

**Interfaces:**
- Consumes: everything Task 1 produces.

- [ ] **Step 1:** `_startup_update_check` / `_manual_update_check` use `fetch_latest_release()` and pass the release to `_show_update_dialog(release)`; button reads "Update".
- [ ] **Step 2:** "Update" → `_install_update(release)`: android → `UrlLauncher().launch_url(asset["browser_download_url"])`; dev or asset missing → `_open_releases_page()`; installed/portable → progress dialog (`ft.ProgressBar`), `download`, then `launch_installer` or `swap_portable` + `Popen([exe])`, then close the DB and quit the app. Bad digest / `OSError` → snack and releases page.
- [ ] **Step 3:** `__init__` calls `updates.remove_old_exe()` when not mobile.
- [ ] **Step 4:** `[Run]` entry: `Filename: "{app}\{#MyAppExeName}"; Flags: nowait skipifnotsilent`.
- [ ] **Step 5: Run** `python -m pytest` → PASS; `python src/main.py` starts.
- [ ] **Step 6: Commit** `feat: install updates from inside the app`.

### Task 3: Docs and changelog

**Files:** `CHANGELOG.md`, `docs/user-guide.md`, `docs/troubleshooting.md`, `README.md`

- [ ] **Step 1:** `### Added in 3.12.0` entry; user guide update sections (Windows and Android); troubleshooting entry for "download didn't match"; README feature row.
- [ ] **Step 2: Commit** `docs: describe built-in updates`.
