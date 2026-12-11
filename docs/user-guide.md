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
- [Ask your memories](#ask-your-memories)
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

At startup, Time Capsule checks GitHub for a newer release and offers to open
the download page if there is one. To check yourself, use
**⋮ menu → Check for updates**. Installing a new version over the old one
keeps all your data.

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

1. Click the **+** button in the bottom-right corner.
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
category has a color, used for the memory card accent, the category chip, and
the stats chart. Deleting a category keeps its memories; they become
uncategorized.

## Ask your memories

Ask a question in plain language and get a short answer with links to the
memories it came from. There are two ways to power it:

| | Ollama (default) | Claude |
| --- | --- | --- |
| Where it runs | On your computer | Anthropic's servers |
| What leaves your computer | Nothing | Your question and the memories looked up to answer it |
| Cost | Free | Paid per question from your Anthropic API credits |
| Setup | Install Ollama and about 5 GB of models | Sign in with an Anthropic Console account |

Everything else in Time Capsule works the same without either.

### One-time setup with Ollama

1. Install Ollama from [ollama.com](https://ollama.com) and leave it running.
2. Download the two models Time Capsule uses (about 5 GB in total). Open a
   terminal and run:

   ```powershell
   ollama pull nomic-embed-text
   ```

   ```powershell
   ollama pull qwen2.5:7b
   ```

### One-time setup with Claude

Use this if you cannot or do not want to run Ollama. It needs the installed
version of Time Capsule (the setup program), not the portable copy.

1. Open **⋮ menu → Ask your memories** and click the sliders button next to
   **Ask**.
2. Set **Answer with** to **Claude (Anthropic, online)**.
3. Click **Sign in with Anthropic**. Your browser opens
   [platform.claude.com](https://platform.claude.com). Sign in to your
   Anthropic Console account, or create one, and approve the request. You
   have five minutes.
4. Back in Time Capsule, the model list fills in and the button changes to
   **Sign out of Anthropic**.

Each question is billed to that account's API credits. A Console account is
a developer account, separate from a claude.ai subscription. Max, Ultra, and
Team plans include monthly API credits you can claim for it under
**Settings → Billing** on claude.ai. Time Capsule does not accept API keys.

With Claude selected, each question sends your question and the memories
Claude looks up (titles, dates, categories, and notes) to Anthropic. Photos
are never sent. The line at the bottom of the dialog always says which mode
you are in. To go back, set **Answer with** to **Ollama**.

The sign-in is stored in `%APPDATA%\TimeCapsule\anthropic`. It is not
included in backups and is separate from any other Anthropic tool on the
computer. It runs out after a few weeks: when Time Capsule says the sign-in
could not be used, sign in again. To remove it, click **Sign out of
Anthropic**.

Claude finds memories by matching words rather than meaning, so a question
that uses different words from the memory can miss. Rephrase with words the
memory is likely to contain.

### Asking a question

1. Open **⋮ menu → Ask your memories**.
2. Type a question and click **Ask** or press Enter. For example:
   - "When did we go to the beach?"
   - "What happened last October?"
   - "What was that Italian place we like?"
3. The answer appears with a card for each memory it used. Click a card to
   open that memory.

The first question after Ollama starts can take up to a minute while the
model loads, and it also indexes your memories. Later questions usually take
a few seconds, and only new or edited memories are indexed again.

### What to expect

- Answers come only from your memories. If nothing fits, you get "I couldn't
  find that in your memories." instead of a guess.
- Only titles, dates, categories, and notes are searched, not photos.
- The model can misread a memory, so check the cited cards when an answer
  matters.

### Choosing models

Click the sliders button next to **Ask** to choose the models:

- **Answer with** switches between Ollama and Claude.
- **Chat model** answers the question. With Ollama, the list shows the
  models you have pulled that support tool calling. With Claude, it shows
  the models your account can use; the default is Claude Opus 5.5, and
  smaller models cost less per question.
- **Search model** (Ollama only) finds the relevant memories. The list shows
  the embedding models you have pulled. Changing it re-indexes your memories
  on the next question.

To add an Ollama model to a list, run `ollama pull <name>` and reopen the
picker. Your choices are remembered and included in backups; the sign-in is
not.

### If it does not work

| Message | What to do |
| --- | --- |
| Ollama isn't running | Start Ollama from the Start menu, then ask again, or switch to Claude |
| The model is not installed | Run the `ollama pull` command shown in the message |
| Ollama took too long | Ask again; the first question is the slowest |
| Sign in to Anthropic first | Click **Sign in with Anthropic** in the model settings (the sliders button) |
| Your Anthropic sign-in could not be used | It has run out or been revoked: sign in again |
| Signing in did not finish | Approve the request in your browser within five minutes, then try again |
| Signing in needs the installed version | Install Time Capsule with the setup program; the portable copy cannot sign in |
| That Claude model is not available | Pick another chat model |
| Anthropic is limiting requests | Wait a minute and ask again |
| Could not reach Anthropic | Check your internet connection |
| Claude returned an error | The message includes Anthropic's reason, such as no credit left on the account |
| Claude declined to answer | Rephrase the question |

## Appearance

Open **⋮ menu → Appearance** to change the app's colors:

- **Accent** colors buttons, year pills, and the app's overall tint.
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
- **Ask your memories is not available.** It needs Ollama or Anthropic's
  sign-in tool, and neither runs on a phone.
- **Back up everything** opens Android's share sheet. Send the `.zip` to a
  cloud drive, a file manager, or your computer.
- The phone and the computer each keep their own memories and do not sync.
  To copy them across, back up on one and **Restore from backup** on the
  other, which replaces everything there.
- To update, install the newer `.apk` over the old one. Uninstalling the app
  deletes the memories on the phone, so back up first.
