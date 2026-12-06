# Time Capsule — User Guide

Time Capsule is a memory journal for the moments that matter: a photo-rich
timeline of any and all events — birthdays, anniversaries, trips, firsts —
with an "On This Day" greeting at every launch and a stats dashboard.

## Installation

1. Download `TimeCapsule-Setup-<version>.exe` from the
   [latest release](https://github.com/tyler-macinnis/time-capsule/releases/latest).
2. Run the installer. It installs just for your user account — no administrator
   prompt — and adds a Start menu shortcut (desktop shortcut optional).
3. Launch **Time Capsule** from the Start menu.

A portable `Time.Capsule.<version>.portable.exe` is also attached to each
release if you prefer to run without installing.

### Updating

Time Capsule checks GitHub for a newer release at startup and offers to open
the download page when one is available. You can also check manually via
**⋮ menu → Check for updates**. Installing a new version over the old one
keeps all of your data.

### Uninstalling

Uninstall from Windows **Settings → Apps**. Your memories and photos are
never deleted by the uninstaller (see [Where your data lives](#where-your-data-lives)).

## The three views

Switch views with the navigation rail on the left.

- **Timeline** — every memory grouped by year, newest first. Each card shows
  the title, date, "time since", notes, photo thumbnails, and category,
  plus edit and delete buttons. Click a card to edit it.
- **Gallery** — every photo across all memories in one grid. Click a photo
  for a full-size viewer with a shortcut to its memory.
- **Stats** — days of history, memories by category, and the next five
  upcoming anniversaries.

## Working with memories

### Adding a memory

1. Click the **+** button in the bottom-right corner.
2. Give it a title (required) and pick a date — anything from 1800 to 2100
   works, so birthdays and long-ago events fit right in.
3. Optionally add notes, a category, and photos.
4. Click **Save**.

Photos are copied into the app's data folder, so the originals can be moved
or deleted afterwards without affecting Time Capsule.

### Editing and deleting

Use the pencil or trash buttons on any timeline card, or click the card
itself (or the **Open memory** button in the photo viewer) to open it.
Change anything and **Save**, or click **Delete** to remove the memory along
with its photos. Deleting always asks for confirmation.

### Searching

Type in the search box in the title bar. The timeline filters live across
titles, notes, and categories.

## Ask your memories

Ask a question in plain language and get a short answer that points to the
memories it came from. Everything runs on your own computer through
[Ollama](https://ollama.com), a free program that runs AI models locally. No
memory, question, or answer is sent anywhere.

### One-time setup

1. Install Ollama from [ollama.com](https://ollama.com) and leave it running.
2. Download the two models Time Capsule uses (about 5 GB in total). Open a
   terminal and run:

   ```powershell
   ollama pull nomic-embed-text
   ```

   ```powershell
   ollama pull qwen2.5:7b
   ```

The rest of Time Capsule works the same whether or not Ollama is installed.

### Asking a question

1. Open **⋮ menu → Ask your memories**.
2. Type a question and click **Ask** (or press Enter). For example:
   - "When did we go to the beach?"
   - "What happened last October?"
   - "What was that Italian place we like?"
3. The answer appears with a card for each memory it is based on. Click a
   card to open that memory.

The first question after Ollama starts can take up to a minute while the
model loads. Later questions usually take a few seconds. The first question
also indexes your memories; after that only new and edited memories are
indexed.

### What to expect

- Answers come only from your memories. If nothing fits, the app says
  "I couldn't find that in your memories." instead of guessing.
- Only titles, dates, categories, and notes are searched. Photos are not.
- The model can still misread a memory, so check the cited cards when an
  answer matters.

### If it does not work

| Message | What to do |
| --- | --- |
| Ollama isn't running | Start Ollama from the Start menu, then ask again |
| The model is not installed | Run the `ollama pull` command shown in the message |
| Ollama took too long | Ask again; the first question is the slowest |

### Choosing models

Click the sliders button next to **Ask** to pick which models are used:

- **Chat model** answers the question. Only models you have pulled that
  support tool calling are listed.
- **Search model** finds the relevant memories. Only embedding models you
  have pulled are listed. Changing it re-indexes your memories on the next
  question.

To add a model to the lists, pull it with `ollama pull <name>` and reopen the
picker. Your choices are remembered and included in backups.

## Categories

Open **⋮ menu → Manage categories** to add or remove categories, each with
its own color. The color tints the memory card accent, the category chip,
and the stats chart. Deleting a category keeps its memories — they just
become uncategorized.

## On This Day

When a memory's anniversary lands on today's date, Time Capsule greets you
with it at launch and pins an "On this day" banner to the top of the
timeline.

## Stats

The Stats view shows:

- a **Days of history** counter (from your earliest memory to today),
- total memories and photos,
- memories by category,
- the next five upcoming anniversaries with how long ago each event occurred.

## Backup and restore

- **⋮ menu → Back up everything** saves one `.zip` file containing all your
  memories, categories, settings, and photos. Keep it somewhere safe (cloud
  drive, USB stick).
- **⋮ menu → Restore from backup** loads such a file. It **replaces
  everything** currently in the app, so you are asked to confirm first. Use
  it to move to a new computer or recover after a problem.

The zip is deliberately simple, so your memories stay readable without the
app: a `photos` folder with the original images, and `backup.json`, a plain
text file listing every memory (title, date, notes, category, photo file
names) along with your categories and settings.

CSV export and import were removed in favor of this format.

## Appearance

**⋮ menu → Appearance** recolors the app. Choose **Accent** (buttons, year
pills, the app's overall tint) or **Highlight** (the sparkle on "On this
day" and the Photos stat), then pick one of sixteen presets or type any hex
color. **Reset colors** restores the defaults.

**Mode** is Light, Dark, or System (follow Windows). The sun/moon button in
the title bar toggles light/dark quickly. All choices are remembered and
included in backups.

## Where your data lives

Everything is stored per-user under:

```text
%APPDATA%\TimeCapsule\
├── timecapsule.db   ← memories, categories, settings, search index (SQLite)
└── photos\          ← full-size photos
    └── thumbs\      ← generated thumbnails
```

To back up, copy the whole `TimeCapsule` folder. To restore, copy it back
before launching the app. See the
[troubleshooting guide](troubleshooting.md) for recovery details.

> **Note for upgraders**: versions before 3.0.0 stored data in JSON files next
> to the executable. 3.0.0 starts fresh and does not read those files —
> re-enter your memories by hand.
