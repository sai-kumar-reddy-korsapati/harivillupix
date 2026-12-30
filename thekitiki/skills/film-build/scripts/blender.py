# SPDX-License-Identifier: GPL-3.0-or-later
"""Find ffmpeg and Blender, and run one of our scripts inside Blender, whose Python brings numpy."""
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def ffmpeg():
    found = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not found:
        sys.exit("ffmpeg was not found. Install it (https://ffmpeg.org/download.html) or set FFMPEG to its full path.")
    return found


def places():
    if os.environ.get("BLENDER"):
        yield os.environ["BLENDER"]
        return
    if sys.platform == "darwin":
        yield from glob.glob("/Applications/Blender*.app/Contents/MacOS/Blender")
        yield from glob.glob(str(Path.home() / "Applications/Blender*.app/Contents/MacOS/Blender"))
    elif os.name == "nt":
        for root in {os.environ.get(k) for k in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)")} - {None}:
            yield from glob.glob(root + r"\Blender Foundation\Blender*\blender.exe")
            yield from glob.glob(root + r"\Steam\steamapps\common\Blender\blender.exe")
    else:
        for pattern in ("/opt/blender*/blender", "~/blender*/blender", "~/Downloads/blender*/blender", "/snap/bin/blender"):
            yield from glob.glob(os.path.expanduser(pattern))
    if shutil.which("blender"):
        yield shutil.which("blender")


def find():
    """Path of the newest Blender."""
    found = []
    for path in dict.fromkeys(places()):
        try:
            text = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=90, stdin=subprocess.DEVNULL).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        number = re.search(r"Blender (\d+)\.(\d+)", text)
        if number:
            found.append((tuple(map(int, number.groups())), path))
    if not found:
        sys.exit("No Blender found. Install it from https://www.blender.org/download/ or set BLENDER to its full path.")
    return max(found)[1]


def inside(script, args, quiet=False):
    """Run script (a file) inside Blender without a window. Ends the program with its last lines when it fails."""
    cmd = [find(), "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--", *map(str, args)]
    run = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    said = [x for x in (run.stdout + run.stderr).splitlines() if x.strip() and not re.match(r"(Fra:|Saved:|Blender |Time:|\d\d:\d\d\.\d+ )", x)]
    if run.returncode:
        sys.exit(f"{Path(script).name} failed inside Blender:\n" + "\n".join(said[-12:]))
    if not quiet:
        print("\n".join(said), flush=True)
    return said


def arguments():
    """The arguments meant for our script, whether plain Python or Blender runs it."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
