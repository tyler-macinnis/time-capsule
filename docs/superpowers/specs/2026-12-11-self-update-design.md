# Self-update (3.12.0)

## Why

Updating today means the "Update available" dialog opens the GitHub releases
page and the user picks and downloads the right file. The app should fetch
and install the new version itself, on Windows and Android.

## Goals

- **Windows, installed:** one click downloads the new setup, installs it
  silently, and reopens the app.
- **Windows, portable exe:** one click replaces the exe in place and restarts.
- **Android:** one tap downloads the new APK through the phone's browser; the
  user taps the notification to install (Android always asks).
- Still asks first. The startup check and its `update_check` setting stay.

## Non-goals / anti-goals

- No silent background updates, no update channels or betas.
- Never run a download whose checksum doesn't match: a tampered or truncated
  file must not be installed.
- No new Android permissions or native code.

## Approaches (Android)

- **A. Fully in-app** install via a FileProvider, `REQUEST_INSTALL_PACKAGES`
  and pyjnius. Saves one tap but adds native code that can only be tested on a
  phone with a pipeline-built APK.
- **B. Browser download** of the APK's direct link. One extra tap, no build
  changes. **Chosen.**

Windows has one sensible way per install type (below).

## Design

- `updates.fetch_latest_release()` replaces `fetch_latest_version()` and
  returns the release JSON (tag plus assets) or `None`.
- `updates.find_asset(release, kind)` picks the asset by the names
  `release.yml` uploads: `TimeCapsule-Setup-<v>.exe` (installer),
  `Time.Capsule.<v>.portable.exe` (portable), `TimeCapsule-<v>.apk` (android).
- Install type: not frozen → dev run, falls back to the releases page;
  `unins000.exe` beside the exe → installed; otherwise portable.
- Download runs chunk by chunk with `asyncio.to_thread`, so a progress bar
  updates on the UI loop. The file's SHA-256 must equal the asset's GitHub
  `digest`; a missing or wrong digest deletes the file and says so.
- **Installed:** setup goes to the temp folder, runs with
  `/SILENT /SUPPRESSMSGBOXES /NORESTART`, and the app exits. A new `[Run]`
  entry in `timecapsule.iss` with `skipifnotsilent` reopens the app after a
  silent install.
- **Portable:** the new exe downloads to `<exe>.new` beside the running one;
  the running exe is renamed to `<exe>.old` (Windows allows renaming a running
  exe), `.new` becomes the exe, it launches, and the app exits. The next start
  deletes `<exe>.old`.
- **Android:** `UrlLauncher` opens the APK's `browser_download_url`.
- Any failure (no asset, network, checksum, unwritable folder) shows a snack
  and offers the releases page, as today.

## Left to the builder

Dialog wording, chunk size, progress bar styling.
