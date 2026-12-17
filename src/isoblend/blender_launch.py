"""Find a Blender executable on Windows, macOS and Linux."""

from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ENV_VARS = ("ISOBLEND_BLENDER", "BLENDER_EXE", "BLENDER")


def _version_key(path: str) -> tuple:
    nums = re.findall(r"(\d+(?:\.\d+)+)", path)
    return tuple(int(p) for p in nums[-1].split(".")) if nums else (0,)


def candidates() -> list[str]:
    """Blender executables in the usual install locations, newest first."""
    pats: list[str] = []
    if sys.platform.startswith("win"):
        for root in {os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramW6432", r"C:\Program Files"),
                     os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")}:
            pats += [os.path.join(root, "Blender Foundation", "Blender*", "blender.exe"),
                     os.path.join(root, "blender", "*", "blender.exe"),
                     os.path.join(root, "Blender*", "blender.exe"),
                     os.path.join(root, "Steam", "steamapps", "common", "Blender", "blender.exe")]
    elif sys.platform == "darwin":
        pats += ["/Applications/Blender*.app/Contents/MacOS/Blender",
                 os.path.expanduser("~/Applications/Blender*.app/Contents/MacOS/Blender")]
    else:
        pats += ["/usr/bin/blender", "/usr/local/bin/blender", "/snap/bin/blender", "/opt/blender*/blender",
                 os.path.expanduser("~/blender*/blender"),
                 os.path.expanduser("~/Applications/blender*/blender")]
    found = {p for pat in pats for p in glob.glob(pat) if os.path.isfile(p)}
    return sorted(found, key=_version_key, reverse=True)


def find_blender(explicit: str | None = None) -> str:
    """explicit path → ISOBLEND_BLENDER / BLENDER_EXE / BLENDER → PATH → install locations."""
    for value, source in [(explicit, "--blender")] + [(os.environ.get(v), v) for v in ENV_VARS]:
        if value:
            if not Path(value).is_file():
                raise FileNotFoundError(f"Blender not found at {value} (from {source})")
            return value
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    found = candidates()
    if found:
        return found[0]
    raise FileNotFoundError(
        "Blender not found. Install Blender 4.2 or newer from https://www.blender.org, or point "
        "isoblend to it with --blender PATH or the ISOBLEND_BLENDER environment variable.")


def blender_version(exe: str) -> str:
    out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=120,
                         encoding="utf-8", errors="replace").stdout
    m = re.search(r"Blender\s+(\d+\.\d+(?:\.\d+)?)", out)
    return m.group(1) if m else "unknown"
