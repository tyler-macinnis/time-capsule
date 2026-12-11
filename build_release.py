"""Build the Windows executable (flet pack) and, if available, the installer.

``python build_release.py apk`` builds the Android app instead (flet build).
"""

import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))

# Anthropic's ant CLI, which the installer ships beside the app for "Sign in
# with Anthropic". To move to a newer one, change the version and copy the
# windows_amd64 line from that release's checksums.txt.
ANT_VERSION = "2.19.0"
ANT_SHA256 = "b2319c2025603a76608e9db69f5e57b0bd42adafb41141997d0e8ba3e6db3368"
ANT_URL = (
    "https://github.com/anthropics/anthropic-cli/releases/download/"
    f"v{ANT_VERSION}/ant_{ANT_VERSION}_windows_amd64.zip"
)
ANT_FILES = ("ant.exe", "LICENSE", "LICENSE-MIT")


def app_version() -> str:
    init_py = os.path.join(ROOT, "src", "timecapsule", "__init__.py")
    with open(init_py, "r", encoding="utf-8") as fh:
        match = re.search(r'VERSION = "(.+)"', fh.read())
    if not match:
        raise SystemExit("Could not find VERSION in src/timecapsule/__init__.py")
    return match.group(1)


def build_exe() -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "flet.cli",
            "pack",
            "src/main.py",
            "--name",
            "Time Capsule",
            "--icon",
            "res/time.ico",
            "--add-data",
            "res;res",
            "--product-name",
            "Time Capsule",
            # About 4 MB that only httpx's command-line tool uses; the app
            # never runs it, and httpx works without them.
            *(
                f"--pyinstaller-build-args=--exclude-module={module}"
                for module in ("rich", "pygments", "markdown_it")
            ),
        ],
        check=True,
        cwd=ROOT,
    )


def find_iscc() -> str | None:
    """Locate the Inno Setup compiler."""
    found = shutil.which("ISCC")
    if found:
        return found
    for env in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(env)
        if base:
            candidate = os.path.join(base, "Inno Setup 6", "ISCC.exe")
            if os.path.exists(candidate):
                return candidate
    return None


def fetch_ant(dest: str) -> None:
    """Download the pinned ant CLI into ``dest``, refusing anything else."""
    with urllib.request.urlopen(ANT_URL, timeout=120) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != ANT_SHA256:
        raise SystemExit(
            f"The ant download has SHA-256 {digest}, not the pinned {ANT_SHA256}."
        )
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(dest, members=ANT_FILES)


def build_installer(version: str) -> None:
    iscc = find_iscc()
    if not iscc:
        print("Inno Setup (ISCC.exe) not found — skipping installer build.")
        print("Install it from https://jrsoftware.org/isinfo.php to build the setup.")
        return
    fetch_ant(os.path.join(ROOT, "dist", "ant"))
    subprocess.run(
        [iscc, f"/DAppVersion={version}", os.path.join("installer", "timecapsule.iss")],
        check=True,
        cwd=ROOT,
    )
    print(f"Installer written to dist/TimeCapsule-Setup-{version}.exe")


def android_build_number(version: str) -> int:
    """Android installs an update only over a lower number: 3.9.0 -> 30900."""
    major, minor, patch = (int(part) for part in version.split("."))
    return major * 10000 + minor * 100 + patch


def build_apk(version: str) -> None:
    """Build dist/TimeCapsule-<version>.apk. The pipeline runs this
    (.github/workflows/android.yml). On your own computer the first run asks
    before it downloads the Android SDK, and fetches Flutter and a JDK
    (several GB).

    Without the FLET_ANDROID_SIGNING_* variables the APK is signed with a
    debug key made on the machine that built it: fine to try out, but a phone
    refuses to update it with an APK built anywhere else. See "Building the
    Android app" in docs/developer-guide.md.
    """
    # flet build packages src/ only, so the app's image goes along as its
    # assets folder; icon.png there becomes the launcher icon.
    assets = os.path.join(ROOT, "src", "assets")
    os.makedirs(assets, exist_ok=True)
    image = os.path.join(ROOT, "res", "time.png")
    for name in ("time.png", "icon.png"):
        shutil.copyfile(image, os.path.join(assets, name))
    subprocess.run(
        [
            sys.executable,
            "-m",
            "flet.cli",
            "build",
            "apk",
            "--project",
            "time_capsule",
            "--build-version",
            version,
            "--build-number",
            str(android_build_number(version)),
            # Nobody is there to answer the install prompt in the pipeline.
            *(["--yes"] if os.environ.get("CI") else []),
        ],
        check=True,
        cwd=ROOT,
    )
    apk = os.path.join(ROOT, "dist", f"TimeCapsule-{version}.apk")
    os.makedirs(os.path.dirname(apk), exist_ok=True)
    shutil.copyfile(os.path.join(ROOT, "build", "apk", "TimeCapsule.apk"), apk)
    print(f"APK written to dist/TimeCapsule-{version}.apk")


if __name__ == "__main__":
    version = app_version()
    if sys.argv[1:] == ["apk"]:
        build_apk(version)
    else:
        build_exe()
        build_installer(version)
