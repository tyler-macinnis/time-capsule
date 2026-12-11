"""build_release: Android build number and the flet pin."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "build_release", Path(__file__).parents[1] / "build_release.py"
)
build_release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_release)


def test_android_build_number_rises_with_every_version():
    numbers = [
        build_release.android_build_number(v)
        for v in ("3.9.0", "3.9.1", "3.10.0", "3.99.99", "4.0.0")
    ]
    assert numbers == sorted(set(numbers))


def test_android_build_bundles_the_pinned_flet():
    root = Path(__file__).parents[1]
    pins = [
        re.search(r"flet(?:\[[\w,]+\])?==([\d.]+)", (root / name).read_text())
        for name in ("requirements.txt", "pyproject.toml")
    ]
    assert pins[0].group(1) == pins[1].group(1)
