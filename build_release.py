"""Build the Windows executable (flet pack) and, if available, the installer."""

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


if __name__ == "__main__":
    version = app_version()
    build_exe()
    build_installer(version)
