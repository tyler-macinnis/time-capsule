"""build_release.fetch_ant: the ant CLI shipped with the installer is accepted
only with the pinned checksum (no network: the download is stubbed)."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import zipfile
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "build_release", Path(__file__).parents[1] / "build_release.py"
)
build_release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_release)


def _release_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in ("ant.exe", "LICENSE", "LICENSE-MIT", "man/man1/ant.1.gz"):
            archive.writestr(name, name)
    return buffer.getvalue()


def test_fetch_ant_refuses_a_download_with_the_wrong_checksum(tmp_path, monkeypatch):
    data = _release_zip()
    monkeypatch.setattr(
        build_release.urllib.request, "urlopen", lambda *_, **__: io.BytesIO(data)
    )
    dest = tmp_path / "ant"

    with pytest.raises(SystemExit, match="SHA-256"):
        build_release.fetch_ant(str(dest))
    assert not dest.exists()

    monkeypatch.setattr(build_release, "ANT_SHA256", hashlib.sha256(data).hexdigest())
    build_release.fetch_ant(str(dest))
    assert sorted(p.name for p in dest.iterdir()) == ["LICENSE", "LICENSE-MIT", "ant.exe"]
