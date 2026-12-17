# Time Capsule — Developer Guide

How to run, test, build, and release Time Capsule. For using the app, see the
[user guide](user-guide.md).

Time Capsule is a Windows desktop app, also built for Android, and needs
Python 3.14.

## Running from source

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src/main.py
```

Dependencies are pinned in [requirements.txt](../requirements.txt). App data
(the SQLite database and the `photos` folder) always lives in
`%APPDATA%\TimeCapsule`, wherever the app runs from.

## Tests

```powershell
python -m pytest
```

The tests need no network. CI runs them on every push to `main` and every
pull request into it.

## Building

```powershell
python build_release.py
```

This writes the portable executable to `dist/Time Capsule.exe`. If
[Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed, it also
compiles the installer to `dist/TimeCapsule-Setup-<version>.exe` from
[installer/timecapsule.iss](../installer/timecapsule.iss); otherwise that step is
skipped with a notice.

## Building the Android app

The pipeline builds the APK on a Linux runner, so nothing needs installing
on your computer:

- **CI** builds it for every pull request into `main`. Download the run's
  **Time-Capsule-android** artifact to try a change on a phone before it is
  released. It is signed with a debug key, so it does not install over the
  released app: use **Android** below for that.
- **Release** attaches `TimeCapsule-<version>.apk` to the GitHub release,
  after the Windows files. If the Android job fails, the Windows release is
  already published: fix the cause and re-run that job.
- **Android** builds any branch by hand: **Actions → Android → Run
  workflow**.

All three run `python build_release.py apk`, which reads the settings under
`[tool.flet]` in [pyproject.toml](../pyproject.toml). The same command builds
`dist/TimeCapsule-<version>.apk` on your own computer; the first run
downloads Flutter, a JDK, and the Android SDK (several GB).

### Signing

Android installs an update only over an app signed with the same key. The
pipeline signs with a key kept in two repository secrets. Without them an APK
is signed with a debug key made on the runner: fine to try on a phone, but no
later build installs over it, and uninstalling first deletes the memories on
the phone. The release job refuses to run without the secrets.

Create the key once. Git ignores `*.p12` and `*.pem`, so the files can sit
in the repository's root folder; never put them under `src/` or `res/`,
which are packaged into the apps. The `openssl` that comes with Git is
enough:

```powershell
openssl req -x509 -newkey rsa:4096 -sha256 -days 10000 -noenc -subj "/CN=Time Capsule" -keyout key.pem -out cert.pem
```

```powershell
openssl pkcs12 -export -inkey key.pem -in cert.pem -name timecapsule -keypbe AES-256-CBC -certpbe AES-256-CBC -macalg sha256 -iter 600000 -out timecapsule.p12
```

The second command asks for a password. Store the key and that password as
secrets (the second command below asks you to paste the password), then
delete the two `.pem` files:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("$PWD\timecapsule.p12")) | gh secret set ANDROID_KEYSTORE_BASE64 -R tyler-macinnis/time-capsule
```

```powershell
gh secret set ANDROID_KEYSTORE_PASSWORD -R tyler-macinnis/time-capsule
```

```powershell
Remove-Item key.pem, cert.pem
```

Keep `timecapsule.p12` and its password somewhere safe, such as a password
manager. If they are lost, no new version can be installed over the app
already on a phone.

To sign a build made on your own computer, set
`FLET_ANDROID_SIGNING_KEY_STORE` to the path of `timecapsule.p12`,
`FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD` to its password, and
`FLET_ANDROID_SIGNING_KEY_ALIAS` to `timecapsule`.

### What differs on a phone

The same code runs on both. `TimeCapsuleApp.mobile` (from `page.platform`)
chooses the phone shell, and views read `theme.compact()` for sizes that fit
a narrow screen.

- **Navigation** is a bottom bar, and the search box sits under the app bar.
- **Backup** cannot ask Android for a path to write to. It writes the zip in
  the app's folder, hands it to the share sheet, and deletes it.
- **Data** lives in the app's private folder, which Flet names in
  `FLET_APP_STORAGE_DATA`. Android deletes it when the app is uninstalled.

## Publishing a release

Work reaches `main` the same way every time: `feature/<name>` branches merge
into `develop` by pull request, and `develop` goes to `main` by pull request.
For a release, that pull request comes from a `release/x.y.z` branch, which
adds the version bump.

Releases are built and published by
[.github/workflows/release.yml](../.github/workflows/release.yml) when a
version tag is pushed. It refuses to run unless the tag, the app version, and
the changelog agree, so follow these steps in order (replace `x.y.z` with the
new version):

1. Create a `release/x.y.z` branch from `develop`.
2. Set `VERSION = "x.y.z"` in
   [src/timecapsule/\_\_init\_\_.py](../src/timecapsule/__init__.py).
3. Move the release notes from `## [Unreleased]` into a new
   `## [x.y.z] - YYYY-MM-DD` entry in [CHANGELOG.md](../CHANGELOG.md). The
   workflow uses this entry, unchanged, as the GitHub release notes.
4. Commit (`chore: release x.y.z`), open a pull request into `main`, and merge
   it once CI passes.
5. Tag the merged `main` and push the tag:

   ```powershell
   git switch main
   git pull
   git tag vx.y.z
   git push origin vx.y.z
   ```

6. Open a pull request from `main` into `develop` so the two branches match
   again.

The workflow runs the tests and builds the executable and the installer; a
second job publishes the release with both attached, and the last one attaches
the APK. If a check fails, fix the version or changelog, then delete the tag and
push it again on the fixed commit.
