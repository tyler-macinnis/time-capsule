# Time Capsule — Troubleshooting

Fixes for common problems, and how to back up and recover your data. For how
the app works, see the [user guide](user-guide.md).

## Where things are

| What | Where |
| --- | --- |
| Database (memories, categories, settings) | `%APPDATA%\TimeCapsule\timecapsule.db` |
| Photos | `%APPDATA%\TimeCapsule\photos\` |
| Thumbnails | `%APPDATA%\TimeCapsule\photos\thumbs\` |
| Installed app (default) | `%LOCALAPPDATA%\Programs\Time Capsule\` |

Paste any of these paths into the File Explorer address bar to open them.

## Memories are missing

1. Clear the search box in the title bar. An active search filters the
   timeline.
2. Check which Windows account you are signed in to. Each account has its own
   data in its own `%APPDATA%\TimeCapsule` folder.
3. If the database was deleted or replaced, restore it from a backup (see
   [Restoring a backup](#restoring-a-backup)).

## The timeline is empty after upgrading from before 3.0.0

Versions before 3.0.0 stored data in JSON files (`memories.json`,
`important_dates.json`, `settings.json`) next to the executable. Version 3.0.0
moved to a database in `%APPDATA%\TimeCapsule` and **does not import the old
files**.

Your old data is still next to the old executable. Open `memories.json`, or a
CSV you exported from the old version, in a text editor or spreadsheet; every
memory's title, date, notes, and category is readable there. Re-enter them in
the app.

CSV import was removed after 3.2.0. To bring in a large CSV, install 3.2.0
first, import it, then update to the latest version.

## A photo is missing from the timeline or gallery

Photos are shown from their thumbnails in `photos\thumbs\`. If a thumbnail is
missing, that photo is left out of the timeline and gallery, though the
timeline's "+N" count still includes it.

To fix it, open the memory, remove the photo, and add it again from the
full-size file in `photos\`. This creates a new thumbnail.

## Update check problems

- **"Could not reach GitHub to check for updates"**: you are offline, or a
  firewall blocks `api.github.com`. The app works fully offline. Try again
  later with **⋮ menu → Check for updates**.
- The automatic check at startup never blocks the app and stays silent when
  there is no network.
- **"The update could not be installed; opening the download page"**: the
  download failed, did not match the checksum GitHub publishes for it, or
  (portable exe) the app cannot write to its own folder. Nothing was
  changed; download the new version from the page that opens.
- To turn off the startup check, close the app, run the following in
  PowerShell (requires Python), then start the app again:

  ```powershell
  $db = "$env:APPDATA\TimeCapsule\timecapsule.db"
  $sql = "INSERT INTO settings (key, value) VALUES ('update_check', 'off') ON CONFLICT(key) DO UPDATE SET value = 'off'"
  python -c "import sqlite3, sys; c = sqlite3.connect(sys.argv[1]); c.execute(sys.argv[2]); c.commit()" $db $sql
  ```

## The app will not start

1. Reinstall from the
   [latest release](https://github.com/tyler-macinnis/time-capsule/releases/latest).
   Installing over the top is safe and never touches your data.
2. If it still fails, rename `%APPDATA%\TimeCapsule` to `TimeCapsule.bak` and
   start the app again. If it now starts, the database was damaged. Restore
   from a backup, or [report a bug](#reporting-a-bug) and keep the `.bak`
   folder.

## Backing up

Use **⋮ menu → Back up everything**. It saves one `.zip` with all your photos
and `backup.json`, a readable text file of every memory, category, and
setting. Keep it somewhere safe, such as a cloud drive or USB stick.

If the app will not start, copy the whole `%APPDATA%\TimeCapsule` folder
instead. It holds the database and all photos.

## Restoring a backup

Use **⋮ menu → Restore from backup** and pick the `.zip`. This replaces
everything currently in the app.

To restore a folder you copied by hand:

1. Close Time Capsule.
2. Copy your backed-up `TimeCapsule` folder into `%APPDATA%`, replacing the
   existing one.
3. Start the app.

> Files named `timecapsule.db-wal` or `timecapsule.db-shm` belong to the
> database. Always back up and restore all `timecapsule.db*` files together.

## Reporting a bug

Open an issue at
[github.com/tyler-macinnis/time-capsule/issues](https://github.com/tyler-macinnis/time-capsule/issues)
with what you did, what you expected, and what happened instead.
