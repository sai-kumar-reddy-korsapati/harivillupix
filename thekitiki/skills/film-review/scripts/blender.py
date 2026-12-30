# SPDX-License-Identifier: GPL-3.0-or-later
"""Find the newest Blender on this computer. Used only for the numpy inside it. BLENDER names one to use instead."""
import glob
import os
import re
import shutil
import subprocess
import sys


def places():
    if os.environ.get("BLENDER"):
        yield os.environ["BLENDER"]
        return
    if sys.platform == "darwin":
        patterns = ["/Applications/Blender*.app/Contents/MacOS/Blender", "~/Applications/Blender*.app/Contents/MacOS/Blender"]
    elif os.name == "nt":
        roots = {os.environ.get(k) for k in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)")} - {None}
        patterns = [r + s for r in roots for s in (r"\Blender Foundation\Blender*\blender.exe", r"\Steam\steamapps\common\Blender\blender.exe")]
    else:
        patterns = ["/opt/blender*/blender", "~/blender*/blender", "~/Downloads/blender*/blender", "/snap/bin/blender"]
    for p in patterns:
        yield from glob.glob(os.path.expanduser(p))
    if shutil.which("blender"):
        yield shutil.which("blender")


def version(path):
    try:
        text = subprocess.run([path, "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.search(r"Blender (\d+)\.(\d+)", text)
    return tuple(map(int, found.groups())) if found else None


def find():
    found = [(v, p) for p in dict.fromkeys(places()) for v in [version(p)] if v]
    return max(found)[1] if found else None
