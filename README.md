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
![Platform: Windows | Android](https://img.shields.io/badge/platform-Windows%20%7C%20Android-546E7A)

[**Download**](https://github.com/tyler-macinnis/time-capsule/releases/latest) ·
[User guide](docs/user-guide.md) ·
[Troubleshooting](docs/troubleshooting.md) ·
[Developer guide](docs/developer-guide.md) ·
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
| 💬 | **Ask your memories** | Ask "When did we go to the beach?" and get a short answer that cites the memories it came from, produced on your own computer by a local model, or by Claude if you opt in |
| 📷 | **Photos** | Attach any number of pictures to a memory; thumbnails are generated automatically |
| 🎨 | **Appearance** | Sixteen color presets or any hex color for both the accent and the highlight, in light, dark, or follow-the-system mode |
| 💾 | **Backup** | One-file backup and restore of everything: a zip with your photos and a readable `backup.json` |
| 🗄️ | **SQLite storage** | All data in a per-user database under `%APPDATA%\TimeCapsule` |
| 🚀 | **Installer & updates** | Per-user Inno Setup installer (no admin) and a built-in update check against GitHub releases |
| 📱 | **Android** | The same journal built as an `.apk` for your phone: everything except Ask your memories |

## Installing

Download and run `TimeCapsule-Setup-<version>.exe` from the
[latest release](https://github.com/tyler-macinnis/time-capsule/releases/latest).
It installs for your Windows user only, so it needs no administrator rights.
The [user guide](docs/user-guide.md) covers the portable version, updates,
and everything else.

## Development

To run from source, test, build, or publish a release, and to see how "Ask
your memories" works under the hood, read the
[developer guide](docs/developer-guide.md).
