"""Update check against GitHub Releases, and installing the update it finds."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections.abc import Callable

from . import VERSION, storage

OWNER_REPO = "tyler-macinnis/time-capsule"
RELEASES_API = f"https://api.github.com/repos/{OWNER_REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{OWNER_REPO}/releases/latest"

# The names .github/workflows/release.yml uploads; {v} is "3.12.0". gh's
# "file#name" upload sets the label, so an asset matches by name or label.
ASSET_NAMES = {
    "installer": "TimeCapsule-Setup-{v}.exe",
    "portable": "Time.Capsule.{v}.portable.exe",
    "android": "TimeCapsule-{v}.apk",
}

_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_CHUNK = 1024 * 1024


def parse_version(raw: str) -> tuple[int, int, int] | None:
    """'v3.0.0' or '3.0.0' -> (3, 0, 0); None if not a plain semver."""
    match = _VERSION_RE.match((raw or "").strip())
    if not match:
        return None
    return tuple(int(g) for g in match.groups())  # type: ignore[return-value]


def is_newer(latest: str, current: str = VERSION) -> bool:
    latest_v = parse_version(latest)
    current_v = parse_version(current)
    if latest_v is None or current_v is None:
        return False
    return latest_v > current_v


def changelog_section(text: str, version: str) -> str | None:
    """The body of the `## [version]` entry, found the way release.yml finds it."""
    pattern = rf"(?ms)^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)"
    match = re.search(pattern, text)
    return (match.group(1).strip() or None) if match else None


def whats_new(
    last_run: str | None, current: str = VERSION, has_memories: bool = False
) -> str | None:
    """The notes to show once after an update to current: None on a fresh
    install, the same version, or when the changelog has no entry for it."""
    # 3.12.0 and earlier never recorded last_run_version: memories mean an update.
    last_run = last_run or ("3.12.0" if has_memories else None)
    if not last_run or not is_newer(current, last_run):
        return None
    # The builds put CHANGELOG.md in res/; run from source it is at the root.
    for path in (
        storage.res_path("CHANGELOG.md"),
        os.path.join(os.path.dirname(storage.RES_DIR), "CHANGELOG.md"),
    ):
        try:
            with open(path, encoding="utf-8") as fh:
                return changelog_section(fh.read(), current)
        except OSError:
            continue
    return None


def _request(url: str, accept: str) -> urllib.request.Request:
    return urllib.request.Request(
        url, headers={"Accept": accept, "User-Agent": f"time-capsule/{VERSION}"}
    )


def fetch_latest_release(timeout: float = 5.0) -> dict | None:
    """The latest release as GitHub describes it, or None if the check fails."""
    request = _request(RELEASES_API, "application/vnd.github+json")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.load(response)
    except (OSError, ValueError):
        return None
    return data if parse_version(data.get("tag_name", "")) else None


def find_asset(release: dict, kind: str) -> dict | None:
    """The release's file for 'installer', 'portable' or 'android'."""
    name = ASSET_NAMES[kind].format(v=release["tag_name"].lstrip("v"))
    return next(
        (a for a in release.get("assets", []) if name in (a.get("name"), a.get("label"))),
        None,
    )


def install_kind(
    executable: str = sys.executable, frozen: bool = getattr(sys, "frozen", False)
) -> str:
    """'dev' when run from source, 'installed' by the installer, else 'portable'."""
    if not frozen:
        return "dev"
    folder = os.path.dirname(executable)
    return "installed" if os.path.exists(os.path.join(folder, "unins000.exe")) else "portable"


async def download(
    asset: dict, dest: str, on_progress: Callable[[float], None]
) -> bool:
    """Save the asset to dest. False (and dest deleted) unless its SHA-256
    matches the digest GitHub publishes. Network errors raise OSError."""
    request = _request(asset["browser_download_url"], "application/octet-stream")
    sha = hashlib.sha256()
    try:
        with await asyncio.to_thread(urllib.request.urlopen, request, timeout=30) as response:
            total = int(getattr(response, "headers", {}).get("Content-Length") or 0)
            done = 0
            with open(dest, "wb") as out:
                while chunk := await asyncio.to_thread(response.read, _CHUNK):
                    out.write(chunk)
                    sha.update(chunk)
                    done += len(chunk)
                    if total:
                        on_progress(min(done / total, 1.0))
        ok = asset.get("digest") == f"sha256:{sha.hexdigest()}"
    except BaseException:  # a cut-off download must not be left to run
        ok = False
        raise
    finally:
        if not ok and os.path.exists(dest):
            os.remove(dest)
    if ok:
        on_progress(1.0)
    return ok


def swap_portable(new_path: str, exe_path: str) -> None:
    """Put new_path where the running exe is; Windows lets a running exe be renamed."""
    old = exe_path + ".old"
    if os.path.exists(old):
        os.remove(old)
    os.rename(exe_path, old)
    try:
        os.rename(new_path, exe_path)
    except OSError:
        os.rename(old, exe_path)  # never leave the user without an exe
        raise


def remove_old_exe(exe_path: str = sys.executable) -> None:
    """Delete the exe a portable update left behind."""
    try:
        os.remove(exe_path + ".old")
    except OSError:
        pass


def launch(args: list[str]) -> None:
    """Start a program that outlives this one."""
    subprocess.Popen(
        args,
        # Without this a new exe takes over this one's PyInstaller unpack
        # folder, which is deleted when this app exits.
        env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
        creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
        close_fds=True,
    )


def launch_installer(path: str) -> None:
    """Run the setup without questions; it reopens the app when done."""
    log = os.path.join(os.path.dirname(path), "TimeCapsule-update.log")
    launch([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/LOG={log}"])
