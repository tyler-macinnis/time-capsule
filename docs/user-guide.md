# Time Capsule — User Guide

Time Capsule is a memory journal for the moments that matter: birthdays,
anniversaries, trips, firsts. It keeps them on a photo-rich timeline, greets
you with "On this day" memories at launch, and shows a stats dashboard.

Most actions live in the **⋮ menu** in the title bar. For problems, see the
[troubleshooting guide](troubleshooting.md).

## Contents

- [Installing and updating](#installing-and-updating)
- [Finding your way around](#finding-your-way-around)
- [Working with memories](#working-with-memories)
- [Categories](#categories)
- [Appearance](#appearance)
- [Backup and restore](#backup-and-restore)
- [Where your data lives](#where-your-data-lives)
- [On an Android phone](#on-an-android-phone)

## Installing and updating

### Installing

1. Download `TimeCapsule-Setup-<version>.exe` from the
   [latest release](https://github.com/tyler-macinnis/time-capsule/releases/latest).
2. Run the installer. It installs for your user account only, so it needs no
   administrator prompt. It adds a Start menu shortcut and, optionally, a
   desktop shortcut.
3. Launch **Time Capsule** from the Start menu.

Each release also has a portable `Time.Capsule.<version>.portable.exe` that
runs without installing.

### Updating

At startup, Time Capsule checks GitHub for a newer release and asks whether
to update. To check yourself, use **⋮ menu → Check for updates**.

Choose **Update** and the app downloads the new version, checks that the
download is intact, installs it, and reopens. The installed app runs the new
setup silently; the portable exe replaces itself in place. Your data is kept
either way. If anything goes wrong, the app opens the download page instead.

### Uninstalling

Uninstall from Windows **Settings → Apps**. The uninstaller never deletes
your memories or photos (see [Where your data lives](#where-your-data-lives)).

## Finding your way around

Switch views with the navigation rail on the left.

- **Timeline**: every memory, grouped by year, newest first. Each card shows
  the title, date, time since, notes, photo thumbnails, and category.
- **Gallery**: every photo from every memory in one grid. Click a photo to
  see it full size, with a button to open its memory.
- **Stats**: days of history (from your earliest memory to today), total
  memories and photos, memories by category, and the next five anniversaries
  with how long ago each one happened.

### On this day

When a memory's anniversary falls on today's date, Time Capsule shows it when
you launch the app and pins an "On this day" banner to the top of the
timeline.

## Working with memories

### Adding a memory

1. Click the **+** button at the top of the left-hand bar (on a phone, in
   the bottom-right corner).
2. Enter a title (required) and pick a date. The **Date** button opens a
   calendar: choose the month from the list, type the year, or use the
   arrows, then click the day. Any year works, so old birthdays and events
   fit.
3. Optionally add notes, a category, and photos.
4. Click **Save**.

Photos are copied into Time Capsule's data folder, so you can move or delete
the originals afterwards.

### Editing and deleting

To open a memory, click its timeline card, its pencil button, or **Open
memory** in the photo viewer. Change anything and click **Save**.

To delete a memory and its photos, click the trash button on its card or
**Delete** in the open memory. Time Capsule always asks you to confirm.

### Searching

Type in the search box in the title bar. The timeline filters as you type,
matching titles, notes, and categories.

## Categories

Open **⋮ menu → Manage categories** to add or remove categories. Each
category has a color, used for the dot beside a memory on the timeline, the
category chip, and the stats chart. Deleting a category keeps its memories; they become
uncategorized.

## Appearance

Open **⋮ menu → Appearance** to change the app's colors:

- **Accent** colors the buttons, the year headings, and the other touches of
  color. The page itself stays a warm paper tone (charcoal in dark mode).
- **Highlight** colors the sparkle on "On this day" and the Photos stat.

Pick one of sixteen presets or type any hex color. **Reset colors** restores
the defaults.

**Mode** is Light, Dark, or System (follows Windows). The sun/moon button in
the title bar switches between light and dark. Your choices are remembered
and included in backups.

## Backup and restore

- **⋮ menu → Back up everything** saves one `.zip` file with all your
  memories, categories, settings, and photos. Keep it somewhere safe, such as
  a cloud drive or USB stick.
- **⋮ menu → Restore from backup** loads a backup `.zip`. It **replaces
  everything** in the app, so it asks you to confirm first. Use it to move to
  a new computer or to recover after a problem.

The backup stays readable without the app. It holds a `photos` folder with
the original images and `backup.json`, a plain text file listing every memory
(title, date, notes, category, photo file names), your categories, and your
settings.

## Where your data lives

Everything is stored for your Windows user under:

```text
%APPDATA%\TimeCapsule\
├── timecapsule.db   ← memories, categories, settings, search index (SQLite)
└── photos\          ← full-size photos
    └── thumbs\      ← generated thumbnails
```

If the app will not start, you can back up by copying this whole folder. See
the [troubleshooting guide](troubleshooting.md) for how to restore it, and for
upgrading from versions before 3.0.0.

## On an Android phone

Each release also has a `TimeCapsule-<version>.apk` for Android. Download it
on the phone from the
[latest release](https://github.com/tyler-macinnis/time-capsule/releases/latest),
open it, and allow the install when Android asks.

The phone app has the same timeline, gallery, stats, On this day, categories,
search, appearance, and backup. A few things differ:

- The three tabs are at the bottom, and the search box is under the title
  bar.
- **Back up everything** opens Android's share sheet. Send the `.zip` to a
  cloud drive, a file manager, or your computer.
- The phone and the computer each keep their own memories and do not sync.
  To copy them across, back up on one and **Restore from backup** on the
  other, which replaces everything there.
- To update, choose **Update** when the app offers a new version (or
  **⋮ menu → Check for updates**). The phone downloads the new `.apk`; tap
  the finished download and then **Install**. The first time, Android asks
  you to allow installs from your browser. Uninstalling the app instead
  deletes the memories on the phone, so back up first.
