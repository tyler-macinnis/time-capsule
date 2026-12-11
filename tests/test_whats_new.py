"""What's new: the changelog entry shown once after an update."""

from __future__ import annotations

import pytest

from timecapsule import storage, updates

CHANGELOG = """# Changelog

## [Unreleased]

### Added in 3.14.0

- Not out yet.

## [3.13.0] - 2026-12-12

### Added in 3.13.0

- **What's new.** Shown after an update.

## [3.12.0] - 2026-12-11

- Older.
"""


def test_changelog_section_reads_one_released_entry():
    assert updates.changelog_section(CHANGELOG, "3.13.0") == (
        "### Added in 3.13.0\n\n- **What's new.** Shown after an update."
    )
    assert updates.changelog_section(CHANGELOG, "3.12.0") == "- Older."
    assert updates.changelog_section(CHANGELOG, "3.1.0") is None
    assert updates.changelog_section(CHANGELOG, "3.14.0") is None  # still Unreleased


@pytest.fixture
def bundled_changelog(tmp_path, monkeypatch):
    res = tmp_path / "res"
    res.mkdir()
    (res / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    monkeypatch.setattr(storage, "RES_DIR", str(res))


@pytest.mark.parametrize(
    ("last_run", "current", "has_memories", "shown"),
    [
        (None, "3.13.0", False, False),  # fresh install
        (None, "3.13.0", True, True),  # update from 3.12.0, which kept no version
        ("3.13.0", "3.13.0", True, False),
        ("3.14.0", "3.13.0", True, False),  # went back a version
        ("3.12.0", "3.13.0", False, True),
        ("3.13.0", "3.14.0", True, False),  # no released entry for it
    ],
)
def test_whats_new(bundled_changelog, last_run, current, has_memories, shown):
    notes = updates.whats_new(last_run, current, has_memories)
    assert (notes is not None) == shown
    if shown:
        assert "What's new." in notes


def test_whats_new_without_a_bundled_changelog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "RES_DIR", str(tmp_path / "res"))
    assert updates.whats_new("3.12.0", "3.13.0") is None
