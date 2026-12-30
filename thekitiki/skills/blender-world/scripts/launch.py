# SPDX-License-Identifier: GPL-3.0-or-later
"""Find Blender and run one of our scripts inside it. Plain Python 3.9+, nothing to install.

  python launch.py run_scene SCENE.py --seconds 6 --frames 1,72,144      options: see run_scene.py
  python launch.py joints shots.json                                     options: see joints.py
  python launch.py find                                                  print the Blender it would use

The variable BLENDER names a Blender to use instead of the one found.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEEDS = (5, 0)          # the kit uses the compositor and the animation layers of Blender 5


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


def version(path):
    try:
        text = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=90).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.search(r"Blender (\d+)\.(\d+)", text)
    return tuple(map(int, found.groups())) if found else None


def find():
    """(path, version) of the newest Blender on this computer."""
    found = [(v, p) for p in dict.fromkeys(places()) for v in [version(p)] if v]
    if not found:
        sys.exit("No Blender found. Install it from https://www.blender.org/download/ or set BLENDER to its full path.")
    v, p = max(found)
    if v < NEEDS:
        sys.exit(f"{p} is Blender {v[0]}.{v[1]}; the kit needs {NEEDS[0]}.{NEEDS[1]} or newer (made with 5.2).")
    return p, v


def run(blender, script, args):
    """Run it, show its lines, leave out Blender's own chatter. Returns (exit code, everything it said)."""
    cmd = [blender, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(HERE / (script + ".py")), "--", *args]
    said = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as p:
        for line in p.stdout:
            said.append(line)
            if not re.match(r"(Fra:|Saved:|Blender |Time:|\s*$|\d\d:\d\d\.\d+ )", line):
                print(line, end="", flush=True)
    return p.returncode, "".join(said)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("run_scene", "joints", "find"):
        sys.exit(__doc__)
    script, args = sys.argv[1], sys.argv[2:]
    blender, v = find()
    if script == "find":
        print(blender, "%d.%d" % v)
        return 0
    code, said = run(blender, script, args)
    if code and script == "run_scene" and "ENGINE trying EEVEE" in said and "ENGINE EEVEE works" not in said:
        print("EEVEE took Blender down with it: once more with Cycles on the processor", flush=True)     # no graphics chip, or no driver for it
        code, _ = run(blender, script, [*args, "--engine", "cycles"])
    return code


if __name__ == "__main__":
    sys.exit(main())
