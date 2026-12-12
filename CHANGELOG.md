# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [3.14.0] - 2026-12-11

### Changed in 3.14.0

- **A new look.** Time Capsule now sits on a warm paper background (warm
  charcoal in dark mode) with softly raised cards, and your accent color is
  kept for the things that matter: buttons, year headings, and how long ago
  each memory was. Category names, stars, and colored text are easier to
  read in both modes, whichever accent you pick.
- **Roomier memory cards.** The date and the star, edit, and delete buttons
  share the top line, so a memory's title gets a full line to itself. Long
  titles no longer break into three lines on a phone.
- **The + button heads the left-hand bar on Windows**, where it no longer
  covers the last card. On Android it stays in the bottom-right corner, and
  lists now scroll clear of it.
- **Tidier dialogs.** The add and edit dialog, **Appearance**, and
  **Categories** are only as tall as what they hold, their fields use the
  full width, and **Appearance** switches color and mode with one click.

### Fixed in 3.14.0

- **The calendar fits a phone.** On Android the date picker's Saturday column
  was cut off at the edge of the dialog. Every dialog now uses the width of
  the screen, so the whole month shows.
- The three totals at the top of **Stats** are the same height on a phone,
  and the category bars now fill the width of the card.

## [3.13.0] - 2026-12-11

### Added in 3.13.0

- **Star your favorite memories.** Tap the star on a memory in the timeline
  to mark it, then turn on **Starred only** at the top of the timeline to see
  just those. The filter works together with search, and your stars are kept
  in backups.
- **Photos open full screen.** Click a photo in the Gallery or on a memory
  card to see it full size, fit to the window. Step through the rest with the
  arrow buttons, the Left and Right keys, or a swipe on Android; Escape or the
  close button takes you back.
- **See what changed after an update.** The first time the app opens on a
  new version, it shows that version's release notes once, so you know the
  update landed and what it brought.

## [3.12.0] - 2026-12-11

### Added in 3.12.0

- **The app updates itself.** Choosing **Update** in the update dialog now
  downloads the new version, checks it against the checksum GitHub publishes,
  installs it, and reopens the app, with no trip to the download page. The
  installed app runs the new setup silently; the portable exe replaces itself.
  On Android, the phone downloads the new `.apk` and you tap it to install.

## [3.11.0] - 2026-12-11

### Removed in 3.11.0

- **Ask your memories** is gone, along with its Ollama and Claude support.
  The installer no longer ships Anthropic's `ant` CLI and removes the copy an
  earlier version installed. On first start the app deletes what the
  feature left behind: its search index, its model settings, and the
  Anthropic sign-in in `%APPDATA%\TimeCapsule\anthropic`. Your memories,
  photos, and other settings are untouched.

## [3.10.1] - 2026-12-11

### Changed in 3.10.1

- **The Windows app is about 5 MB smaller** (74 MB instead of 80 MB): it no
  longer carries a web server and text-formatting libraries it never used.

### Fixed in 3.10.1

- **Restore** no longer deletes your current photos when it cannot replace
  the database, for example while a question in Ask your memories is still
  running or a second Time Capsule window is open. It now changes nothing
  and asks you to close the other window or wait, then try again.

## [3.10.0] - 2026-12-10

### Added in 3.10.0

- **An Android app.** Each release now also has a `TimeCapsule-<version>.apk`
  for a phone, with the timeline, gallery, stats, On this day, categories,
  search, appearance, and backup. Tabs sit in a bottom bar, and
  **Back up everything** opens the share sheet so the backup can go to a
  cloud drive or your computer. Ask your memories stays on the computer:
  neither Ollama nor Anthropic's sign-in tool runs on a phone. The phone and
  the computer keep separate memories; move them with backup and restore.

## [3.9.0] - 2026-12-10

### Changed in 3.9.0

- **A larger calendar for a memory's date.** The **Date** button in the
  add and edit dialog now opens a bigger month calendar. Choose any month
  from a list, type the year to jump straight to it, or step month by month
  with the arrows; **Today** returns to the current month. Clicking a day
  picks it and closes the calendar.

## [3.8.0] - 2026-12-10

### Added in 3.8.0

- **Sign in with Anthropic.** With **Answer with** set to Claude, the model
  settings have a **Sign in with Anthropic** button. It opens your browser,
  you approve with your Anthropic Console account, and Ask your memories is
  ready, with no key to create or paste. Each question is billed to that
  account's API credits. **Sign out of Anthropic** revokes the sign-in and
  removes it from the computer.
- The installer now includes Anthropic's `ant` command-line tool
  (Apache-2.0), which carries out the sign-in. It is installed in an `ant`
  folder beside the app, with its license.
- The sign-in is kept in `%APPDATA%\TimeCapsule\anthropic`, outside backups
  and separate from the sign-in other Anthropic tools share.

### Removed in 3.8.0

- **API keys are no longer accepted.** The **Anthropic API key** field is
  gone, and Time Capsule no longer reads a saved key, the
  `ANTHROPIC_API_KEY` variable, or an `ant auth login` made in a terminal.
  If an earlier version saved a key, delete
  `%APPDATA%\TimeCapsule\anthropic_key.txt`.
- The portable copy can no longer answer with Claude, because signing in
  needs the `ant` tool that only the installer includes. Ollama works in
  both as before.

## [3.7.0] - 2026-12-10

### Added in 3.7.0

- **Ask your memories can use an `ant auth login` sign-in instead of a
  pasted key.** With the **Anthropic API key** field left empty, Claude is
  reached with the credential the Anthropic SDK finds on the computer: the
  `ANTHROPIC_API_KEY` variable, or a sign-in made with Anthropic's `ant`
  command-line tool. This is still an Anthropic Console account billed per
  question, not a claude.ai login.

## [3.6.0] - 2026-12-08

### Added in 3.6.0

- **Claude as an option for Ask your memories**, for people who cannot or do
  not want to run Ollama. In the model settings (the sliders button), set
  **Answer with** to Claude and paste an Anthropic API key. Ollama stays the
  default and works as before.
- With Claude selected, the question and the memories it looks up are sent
  to Anthropic; the dialog says so. Claude finds memories by matching words
  instead of meaning, so no search model is needed.
- The API key is stored in `%APPDATA%\TimeCapsule\anthropic_key.txt`, outside
  the database, so it is never written into a backup.

### Changed in 3.6.0

- The model settings now open even when Ollama is not running, so the
  provider can be changed from there.
- New dependency: the `anthropic` package.

## [3.5.0] - 2026-12-06

### Added in 3.5.0

- **Ask your memories** in the ⋮ menu: type a question such as "When did we
  go to the beach?" and get a short answer with the memories it came from.
  Click a cited memory to open it.
- Answers are produced on your own computer by [Ollama](https://ollama.com);
  no memory, question, or answer leaves the machine. Ollama is optional, and
  the rest of the app works without it.
- The model looks memories up through three read-only tools (search by
  meaning, list by date range and category, and get one memory). An answer
  is shown only if every memory it cites was actually returned by one of
  those lookups; otherwise the app says it could not find the answer.
- A model picker in the Ask dialog (the sliders button): choose the chat
  model and the search model from the models you have pulled. Only models
  that can do the job are listed.
- Clear messages when Ollama is not running, when a model has not been
  downloaded (with the `ollama pull` command to run), and when there are no
  memories yet.
- An evaluation suite in `evals/` (synthetic memories, questions, and a
  runner that writes `evals/results.md`), run locally against Ollama.

### Changed in 3.5.0

- The database gains an `embeddings` table that holds the search index.
  Existing databases are upgraded automatically when the app opens. The
  index is rebuilt as needed, so it is not included in backups.

## [3.4.1] - 2026-12-04

### Fixed in 3.4.1

- **Restore** no longer leaves the app unable to save when the chosen zip is
  unreadable in an unexpected way (for example password-protected); it now
  says the file is not a backup and changes nothing.
- **Restore** rejects backups whose photo names point outside the photos
  folder, so deleting a memory can never delete other files.
- **Restore** moves the old photos aside before replacing anything, so a
  photo held open by another program can no longer hide every restored photo.
- **Backup** writes to a temporary file first, so a failed backup no longer
  destroys an older backup with the same name.
- Deleting a memory from its edit dialog now also removes photos added in that
  same dialog instead of leaving them on disk.
- The light/dark button now flips what you see when the mode is System.

## [3.4.0] - 2026-11-18

### Added in 3.4.0

- **Highlight color** in Appearance: a second customizable color, used for
  the "On this day" sparkle and the Photos stat.
- Eight more color presets (sixteen in total), usable for either color.
- **System** mode, which follows the Windows light/dark setting.
- **Reset colors** button in Appearance.
- Screenshots and badges in the README.

### Changed in 3.4.0

- New app icon: an hourglass with gold sand inside a rose-capped glass
  lantern, on a light tile. It is used for the window, the executable, the
  installer, and the About dialog.

## [3.3.0] - 2026-11-17

### Added in 3.3.0

- **Back up everything** and **Restore from backup** in the ⋮ menu. A backup
  is a single `.zip` holding every photo plus `backup.json`, a readable
  text file of all memories, categories, and settings. Restoring replaces
  all current data after a confirmation, and a file that is not a valid
  backup is rejected without changing anything.

### Removed in 3.3.0

- **Export to CSV** and **Import from CSV**. The zip backup replaces them:
  it is just as readable outside the app and also carries photos,
  categories, and settings. To bring an old CSV in, import it with 3.2.0
  before upgrading.

### Fixed in 3.3.0

- Thumbnails of phone photos are no longer sideways: the rotation stored in
  the photo's EXIF data is now applied when the thumbnail is made. Existing
  thumbnails are not regenerated.
- Editing a memory whose category no longer exists keeps that category in
  the dropdown instead of dropping it.
- Photo files are now deleted only after the database change succeeds.

### Changed in 3.3.0

- Photos that cannot be read (e.g. HEIC) are named in the memory dialog
  instead of being dropped silently.

## [3.2.0] - 2026-06-12

### Added in 3.2.0

- The app version is shown in the window titlebar and next to the app name in
  the app bar.

### Fixed in 3.2.0

- Timeline memory cards render again. A layout bug (stretched rows inside the
  scrolling list) made every card invisible, leaving only the year headers.

### Changed in 3.2.0

- The timeline is redesigned as a vertical timeline: a continuous rail with a
  category-colored dot per memory, accent-tinted year pills, and month
  markers between entries.
- Searching now shows how many memories matched, and a dedicated
  "no matches" state when nothing does.
- The smoke test script is replaced by a full pytest unit test suite
  (`tests/`) covering storage, models, state, date utilities, update checks,
  theming, and headless construction of every view.

## [3.1.0] - 2026-06-12

### Added in 3.1.0

- Edit and delete buttons directly on each timeline card (delete asks for
  confirmation). Editing is still also available by clicking a card.
- "Days of history" stat: days from your earliest memory to today.

### Fixed in 3.1.0

- Memories can be dated anywhere from 1800 to 2100 — birthdays and other
  long-ago events fit on the timeline, in the gallery, in stats, and in
  On This Day.
- Upcoming anniversaries in Stats now show how long ago each event occurred in
  years, months, and days instead of years only.

### Changed in 3.1.0

- Time Capsule now tracks any and all events: the relationship-specific
  "our start date" concept is gone, along with the "Our story" section,
  "Days together" card, and milestone badges in Stats.
- Upgraded the UI framework from Flet 0.28 to Flet 0.85 (the Flet 1.0 line):
  dialogs, file pickers, and the update check now use the new async APIs.
- Slimmed direct dependencies to three: `flet[all]`, `pillow`, and
  `pyinstaller` — all at their latest versions.

### Removed in 3.1.0

- "Set our start date" menu item and the start-date picker; any stored
  start date setting is ignored.
- `python-dateutil` dependency; the "time since" calculation is now pure
  standard library.

## [3.0.0] - 2026-06-12

> **Breaking change**: data is now stored in a SQLite database under
> `%APPDATA%\TimeCapsule`. Data from earlier versions (`memories.json`,
> `important_dates.json`, `settings.json`) is **not** migrated — 3.0.0 starts
> fresh. Re-enter memories manually or bring them over with CSV import.

### Added in 3.0.0

- SQLite storage (`%APPDATA%\TimeCapsule\timecapsule.db`) with WAL journaling,
  foreign-key enforcement, and a versioned schema for future migrations.
- Windows installer built with Inno Setup: per-user install (no admin prompt),
  Start menu and optional desktop shortcuts, clean uninstall that preserves data.
- Update check on startup and a "Check for updates" menu item: compares the
  running version against the latest GitHub release and offers to open the
  download page. Silent on network failure; disable with the `update_check`
  setting.
- `docs/` folder with a user guide and troubleshooting guide.

### Changed in 3.0.0

- App data (database and photos) now lives in `%APPDATA%\TimeCapsule` instead
  of next to the executable.
- Settings moved from `settings.json` into the database.
- Release builds now produce both the installer and a portable `.exe`.
- Timeline photo strip now shows an accurate "+N" count when some thumbnails
  are missing from disk.

### Removed in 3.0.0

- JSON storage (`memories.json`, `settings.json`) and the automatic v1
  migration of `important_dates.json`/`categories.json`.

## [2.0.1] - 2026-06-12

### Fixed in 2.0.1

- Fixed startup error on Windows (`module 'flet' has no attribute 'animation'`) by
  using `ft.Animation` directly, as required by flet 0.28.x.

## [2.0.0] - 2026-06-11

### Added in 2.0.0

- Photo attachments on memories, with automatic thumbnails and a gallery view.
- "On This Day" startup greeting and timeline banner for anniversaries of past memories.
- Love-stats dashboard: days together, milestones, memories by category, upcoming anniversaries.
- Customizable appearance: eight theme presets, custom accent color, and a persisted
  light/dark mode preference.
- Window icon (and multi-size `res/time.ico` used for the executable).
- VS Code `tasks.json` with run, test, build, install, and icon-regeneration tasks.
- Automatic one-way migration of v1 `important_dates.json` / `categories.json`
  (originals backed up as `.bak`).

### Changed in 2.0.0

- Complete UI rewrite from CustomTkinter to [Flet](https://flet.dev) with timeline,
  gallery, and stats views.
- Data now stored in `memories.json` (ISO dates, schema v2) plus `settings.json`.
- CSV export/import now uses file dialogs instead of hard-coded paths; legacy v1
  CSV columns and date formats are still accepted on import.
- Build script now packages with `flet pack`.

### Removed in 2.0.0

- CustomTkinter, tkcalendar, pipdeptree, and pur dependencies.

## [1.1.2] - 2024-08-04

### Fixed in 1.1.2

- Fixed `SCRIPT_DIR` for PyInstaller.

## [1.1.1] - 2024-08-01

### Fixed in 1.1.1

- Added necessary hidden import for tkcalender. See the
  [tkcalendar PyInstaller HOWTO](https://tkcalendar.readthedocs.io/en/stable/howtos.html#pyinstaller)
  for more info.

## [1.1.0] - 2024-07-30

### Added in 1.1.0

- Added support for categories.

### Changed in 1.1.0

- Moved buttons to the left side of the GUI.

## [1.0.2] - 2024-07-28

### Added in 1.0.2

- Improved the way that "time since" is calculated.

## [1.0.1] - 2024-07-28

### Fixed in 1.0.1

- Fixed minimum size for windows.

## [1.0.0] - 2024-07-22

### Added in 1.0.0

- Added initial release.
