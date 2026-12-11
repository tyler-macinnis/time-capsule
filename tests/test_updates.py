"""Tests for update-check version parsing and comparison."""

from __future__ import annotations

import pytest

from timecapsule.updates import is_newer, parse_version


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("v3.0.0", (3, 0, 0)),
        ("3.0.0", (3, 0, 0)),
        ("  v1.22.333  ", (1, 22, 333)),
        ("not-a-version", None),
        ("v3.0", None),
        ("3.0.0.1", None),
        ("v3.0.0-beta", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_version(raw, expected):
    assert parse_version(raw) == expected


@pytest.mark.parametrize(
    ("latest", "current", "expected"),
    [
        ("v3.2.0", "3.1.0", True),
        ("v3.1.1", "3.1.0", True),
        ("v4.0.0", "3.9.9", True),
        ("v3.1.0", "3.1.0", False),
        ("v3.0.9", "3.1.0", False),
        ("v2.9.9", "3.0.0", False),
        ("garbage", "3.1.0", False),
        ("v3.2.0", "garbage", False),
    ],
)
def test_is_newer(latest, current, expected):
    assert is_newer(latest, current) is expected


def test_is_newer_defaults_to_app_version():
    from timecapsule import VERSION

    assert is_newer(f"v{VERSION}") is False


# ------------------------------------------------------------- self-update

import asyncio
import hashlib
import io
import os

from timecapsule import updates

RELEASE = {
    "tag_name": "v3.12.0",
    "assets": [
        {"name": "TimeCapsule-Setup-3.12.0.exe"},
        {"name": "Time.Capsule.exe", "label": "Time.Capsule.3.12.0.portable.exe"},
        {"name": "TimeCapsule-3.12.0.apk"},
    ],
}


@pytest.mark.parametrize(
    ("kind", "name"),
    [
        ("installer", "TimeCapsule-Setup-3.12.0.exe"),
        ("portable", "Time.Capsule.exe"),
        ("android", "TimeCapsule-3.12.0.apk"),
    ],
)
def test_find_asset(kind, name):
    assert updates.find_asset(RELEASE, kind)["name"] == name


def test_find_asset_missing():
    release = {"tag_name": "v3.12.0", "assets": [{"name": "TimeCapsule-Setup-3.12.0.exe"}]}
    assert updates.find_asset(release, "android") is None


def test_install_kind(tmp_path):
    exe = str(tmp_path / "Time Capsule.exe")
    assert updates.install_kind(exe, frozen=False) == "dev"
    assert updates.install_kind(exe, frozen=True) == "portable"
    (tmp_path / "unins000.exe").write_bytes(b"")
    assert updates.install_kind(exe, frozen=True) == "installed"


def _serve(monkeypatch, payload: bytes):
    monkeypatch.setattr(
        updates.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(payload)
    )


def _asset(digest: str | None) -> dict:
    return {"browser_download_url": "https://example.invalid/x", "digest": digest}


def test_download_good_digest(monkeypatch, tmp_path):
    payload = os.urandom(3 * 1024 * 1024 + 7)
    _serve(monkeypatch, payload)
    dest = tmp_path / "setup.exe"
    seen = []
    digest = "sha256:" + hashlib.sha256(payload).hexdigest()
    ok = asyncio.run(updates.download(_asset(digest), str(dest), seen.append))
    assert ok is True
    assert dest.read_bytes() == payload
    assert seen[-1] == 1.0


@pytest.mark.parametrize("digest", ["sha256:" + "0" * 64, None])
def test_download_bad_digest_deletes(monkeypatch, tmp_path, digest):
    _serve(monkeypatch, b"truncated")
    dest = tmp_path / "setup.exe"
    assert asyncio.run(updates.download(_asset(digest), str(dest), lambda f: None)) is False
    assert not dest.exists()


def test_swap_portable_replaces_old(tmp_path):
    exe = tmp_path / "Time Capsule.exe"
    exe.write_bytes(b"current")
    (tmp_path / "Time Capsule.exe.old").write_bytes(b"older")
    new = tmp_path / "Time Capsule.exe.new"
    new.write_bytes(b"newest")
    updates.swap_portable(str(new), str(exe))
    assert exe.read_bytes() == b"newest"
    assert (tmp_path / "Time Capsule.exe.old").read_bytes() == b"current"
    assert not new.exists()


def test_swap_portable_restores_exe_when_second_rename_fails(monkeypatch, tmp_path):
    exe = tmp_path / "Time Capsule.exe"
    exe.write_bytes(b"current")
    new = tmp_path / "Time Capsule.exe.new"
    new.write_bytes(b"newest")
    real_rename = os.rename

    def rename(src, dst):
        if src == str(new):
            raise PermissionError("held by a virus scanner")
        real_rename(src, dst)

    monkeypatch.setattr(updates.os, "rename", rename)
    with pytest.raises(PermissionError):
        updates.swap_portable(str(new), str(exe))
    assert exe.read_bytes() == b"current"


def test_remove_old_exe(tmp_path):
    exe = tmp_path / "Time Capsule.exe"
    old = tmp_path / "Time Capsule.exe.old"
    old.write_bytes(b"older")
    updates.remove_old_exe(str(exe))
    assert not old.exists()
    updates.remove_old_exe(str(exe))  # nothing left: no error


def test_download_error_midway_deletes(monkeypatch, tmp_path):
    class Dropped(io.BytesIO):
        def read(self, size=-1):
            if self.tell():
                raise OSError("connection reset")
            return super().read(size)

    monkeypatch.setattr(
        updates.urllib.request, "urlopen", lambda *a, **k: Dropped(os.urandom(2 * 1024 * 1024))
    )
    dest = tmp_path / "setup.exe"
    with pytest.raises(OSError):
        asyncio.run(updates.download(_asset("sha256:x"), str(dest), lambda f: None))
    assert not dest.exists()


# The shell's update flow, driven with a stand-in for TimeCapsuleApp.

from types import SimpleNamespace

from timecapsule.app import TimeCapsuleApp


def _shell(calls: list):
    async def close_window():
        calls.append("window closed")

    noop = lambda *_: None
    return SimpleNamespace(
        mobile=False,
        page=SimpleNamespace(
            show_dialog=noop, pop_dialog=noop, window=SimpleNamespace(close=close_window)
        ),
        state=SimpleNamespace(db=SimpleNamespace(close=lambda: calls.append("db closed"))),
        _snack=noop,
        _open_releases_page=lambda: calls.append("releases page"),
    )


def _install(monkeypatch, kind, downloaded=True, swap_error=False, error=None):
    calls = []

    async def fake_download(asset, dest, on_progress):
        calls.append("download")
        if error:
            raise error
        return downloaded

    def fake_swap(new, exe):
        if swap_error:
            raise PermissionError("read-only folder")
        calls.append("swapped")

    monkeypatch.setattr(updates, "install_kind", lambda: kind)
    monkeypatch.setattr(updates, "download", fake_download)
    monkeypatch.setattr(updates, "swap_portable", fake_swap)
    monkeypatch.setattr(updates, "launch", lambda args: calls.append("launched"))
    monkeypatch.setattr(updates, "launch_installer", lambda p: calls.append("installer"))
    asyncio.run(TimeCapsuleApp._install_update(_shell(calls), RELEASE))
    return calls


def test_install_update_from_source_opens_releases_page(monkeypatch):
    assert _install(monkeypatch, "dev") == ["releases page"]


def test_install_update_runs_installer_then_quits(monkeypatch):
    assert _install(monkeypatch, "installed") == [
        "download", "installer", "db closed", "window closed"
    ]


def test_install_update_swaps_portable_then_quits(monkeypatch):
    assert _install(monkeypatch, "portable") == [
        "download", "swapped", "launched", "db closed", "window closed"
    ]


def test_install_update_bad_download_keeps_app_running(monkeypatch):
    assert _install(monkeypatch, "installed", downloaded=False) == [
        "download", "releases page"
    ]


def test_install_update_unwritable_folder_keeps_app_running(monkeypatch):
    assert _install(monkeypatch, "portable", swap_error=True) == [
        "download", "releases page"
    ]


def test_install_update_unexpected_error_keeps_app_running(monkeypatch):
    error = ValueError("bad Content-Length")
    assert _install(monkeypatch, "installed", error=error) == [
        "download", "releases page"
    ]
