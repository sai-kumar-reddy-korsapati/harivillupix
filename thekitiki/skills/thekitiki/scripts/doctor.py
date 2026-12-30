#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Is this computer ready to make a film? Looks, draws one small picture, says what is missing and the command for it.

  python doctor.py              look at everything, draw a test picture, estimate the hours for a 60-second film
  python doctor.py --no-draw    only look: a few seconds
  python doctor.py --film       afterwards make a first small film, films/first-film/rough.mp4
  python doctor.py --anyway     draw although the computer is short of memory or very busy

It installs nothing and changes nothing outside films/first-film. Run it as often as you like.
BLENDER and FFMPEG name a program to use instead of the one found.
Exit code: 0 ready, 1 something has to be repaired, 2 all is there, but no test picture was drawn.
"""
import argparse
import ctypes
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]        # the folder in which the skills stand side by side
NAMES = ("thekitiki", "story", "voice-timing", "blender-world", "film-build", "film-review")
ADD = "Restore the six sibling folders from the HarivilluPix ZIP, then run the check again."
SYSCTL = "/usr/sbin/sysctl"
MAC, WIN = sys.platform == "darwin", os.name == "nt"
PROBE = 4                                           # samples of the test picture on the processor
FULL_CPU = 24                                       # a full-size picture with 32 samples costs so many times the test picture: processor seconds of one scene at 2 and 8 samples, drawn out in a line
NEEDS, MADE_WITH = (5, 0), (5, 2)
ENCODERS = ("libx264", "aac")
PICTURES = 60 * 24                                  # of a 60-second film

broken = []


def ok(text):
    print("[ok]    " + text, flush=True)


def note(text):
    print("[note]  " + text, flush=True)


def fix(text, how):
    broken.append(text)
    print(f"[FIX]   {text}\n        -> {how}", flush=True)


def said(cmd, seconds=90):
    """What a program prints, or None when it does not run."""
    try:
        p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=seconds)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout + p.stderr


# ---------------------------------------------------------------- the commands; the same as in references/setup.md

def intel_mac():
    return MAC and platform.machine() == "x86_64" and "1" not in (said([SYSCTL, "-n", "hw.optional.arm64"]) or "")      # an Intel Python on an Apple chip says x86_64 too


def get_blender():
    page = "download Blender 5.2 LTS from https://www.blender.org/download/lts/"
    if MAC:
        return "brew install --cask blender@lts" if shutil.which("brew") else page + " and drag it into Applications"
    if WIN:
        return "winget install --id BlenderFoundation.Blender --exact --version 5.2.3" if shutil.which("winget") else page
    if platform.machine().lower() in ("aarch64", "arm64"):
        return "blender.org has no Blender for Linux on ARM processors; use another computer"
    return "sudo snap install blender --channel=5.2lts/stable --classic" if shutil.which("snap") else page + " and unpack it in your home folder"


def get_ffmpeg():
    if MAC:
        return "brew install ffmpeg" if shutil.which("brew") else "install Homebrew from https://brew.sh, then: brew install ffmpeg"
    if WIN:
        return "winget install --id Gyan.FFmpeg --exact   (then open a new terminal)"
    for tool, command in (("apt-get", "sudo apt-get install ffmpeg"), ("pacman", "sudo pacman -S ffmpeg"),
                          ("dnf", "switch on RPM Fusion (https://rpmfusion.org/Configuration), then: sudo dnf swap ffmpeg-free ffmpeg --allowerasing")):
        if shutil.which(tool):
            return command
    return "https://ffmpeg.org/download.html"


# ---------------------------------------------------------------- looking

def blender_places():
    if os.environ.get("BLENDER"):
        return [os.environ["BLENDER"]]
    if MAC:
        patterns = ["/Applications/Blender*.app/Contents/MacOS/Blender", "~/Applications/Blender*.app/Contents/MacOS/Blender"]
    elif WIN:
        roots = {os.environ.get(k) for k in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)")} - {None}
        patterns = [r + s for r in roots for s in (r"\Blender Foundation\Blender*\blender.exe", r"\Steam\steamapps\common\Blender\blender.exe")]
    else:
        patterns = ["/opt/blender*/blender", "~/blender*/blender", "~/Downloads/blender*/blender", "/snap/bin/blender"]
    found = [f for p in patterns for f in glob.glob(os.path.expanduser(p))]
    return list(dict.fromkeys(found + [p for p in [shutil.which("blender")] if p]))


def library_fix(text):
    for library, package in (("libEGL.so.1", "libegl1"), ("libGL.so.1", "libgl1")):
        if library in text and ("cannot open shared object file" in text or "Couldn't open " + library in text):
            return f"missing {library}. On Debian or Ubuntu: sudo apt-get install {package}"
    return None


def look_blender():
    """(path, version) or None."""
    if intel_mac():
        fix("this Mac has an Intel processor; Blender 5 needs an Apple chip (M1 or newer)", "use another computer: references/computer-and-cost.md")
        return None
    found, missing = [], None
    for path in blender_places():
        text = said([path, "--version"]) or ""
        missing = missing or library_fix(text)
        v = re.search(r"Blender (\d+)\.(\d+)", text)
        if v:
            found.append(((int(v[1]), int(v[2])), path))
    if not found:
        named = os.environ.get("BLENDER")
        if missing:
            fix("Blender cannot start", missing)
        elif named:
            fix(f"the variable BLENDER names {named}, and that does not start", "correct the variable or remove it")
        else:
            fix("Blender is not here", get_blender())
        return None
    v, path = max(found)
    if v < NEEDS:
        fix(f"Blender {v[0]}.{v[1]} is too old, {NEEDS[0]}.{NEEDS[1]} or newer is needed", get_blender())
        return None
    ok(f"Blender {v[0]}.{v[1]}   {path}")
    if v != MADE_WITH:
        note(f"these skills were made with Blender {MADE_WITH[0]}.{MADE_WITH[1]}; other versions are not tested")
    return path, v


def look_ffmpeg():
    named = os.environ.get("FFMPEG")
    path = shutil.which(named or "ffmpeg")
    if not path:
        waiting = WIN and glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe"))
        if named:
            fix(f"the variable FFMPEG names {named}, and that is not a program", "correct the variable or remove it")
        elif waiting:
            fix("ffmpeg is installed, but this window does not know it yet", "close the terminal and the agent, open them again")
        else:
            fix("ffmpeg is not here", get_ffmpeg())
        return None
    text = said([path, "-hide_banner", "-encoders"])
    if text is None:
        fix(f"{path} does not start", get_ffmpeg())
        return None
    missing = [e for e in ENCODERS if not re.search(rf"^ \S+ {e}\s", text, re.M)]
    if missing:
        fix(f"{path} cannot write {' and '.join(missing)}, which phones play", get_ffmpeg())
        return None
    ok(f"ffmpeg with {' and '.join(ENCODERS)}   {path}")
    return path


def look_python():
    v = ".".join(map(str, sys.version_info[:3]))
    if sys.version_info < (3, 9):
        fix(f"Python {v} is too old, 3.9 or newer is needed", "references/setup.md, part Python")
    else:
        ok(f"Python {v}")
    try:
        import numpy  # noqa: F401
    except ImportError:
        ok("numpy is not in this Python and need not be: the skills use the one inside Blender")


def look_disk(folder):
    free = shutil.disk_usage(folder).free / 1e9
    if free < 8:
        fix(f"only {free:.0f} GB free on the disk of {folder}; a film needs about 8 while it is made", "make room, or work in a folder on another disk")
    else:
        ok(f"{free:.0f} GB free on this disk (a film needs about 8 while it is made)")


def memory():
    """(GB built in, GB free now or None, is the system itself short of it). None where it cannot be read."""
    if MAC:
        level = (said([SYSCTL, "-n", "kern.memorystatus_vm_pressure_level"]) or "").strip()
        size = (said([SYSCTL, "-n", "hw.memsize"]) or "").strip()
        return (int(size) / 2**30 if size.isdigit() else None), None, level in ("2", "4")
    if WIN:
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                (n, ctypes.c_uint64) for n in ("total", "free", "page", "page_free", "virtual", "virtual_free", "extended")]
        s = Status(length=ctypes.sizeof(Status))
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
            return None, None, False
        return s.total / 2**30, s.free / 2**30, s.free < 2 * 2**30
    try:
        read = dict(re.findall(r"^(\w+):\s+(\d+)", Path("/proc/meminfo").read_text(encoding="utf-8"), re.M))
        free = int(read["MemAvailable"]) / 2**20
        return int(read["MemTotal"]) / 2**20, free, free < 2
    except (OSError, KeyError):
        return None, None, False


def look_room():
    """Is there memory and time for Blender at this moment? Returns the reason why not, or an empty string."""
    size, free, short = memory()
    why = []
    if size is None:
        note("could not read how much memory this computer has")
    elif size < 7.5:
        note(f"{size:.0f} GB memory; Blender names 8 as its minimum. Small scenes only, close everything else")
    else:
        ok(f"{size:.0f} GB memory" + (f", {free:.0f} free now" if free is not None else "") + ("" if size > 30 else " (Blender recommends 32, its minimum is 8)"))
    if short:
        why.append("short of free memory")
    cores = os.cpu_count() or 1
    load = os.getloadavg()[0] if hasattr(os, "getloadavg") else 0
    if load > 2 * cores:
        why.append(f"very busy ({load:.0f} tasks wait for {cores} processor cores)")
    return " and ".join(why)


def look_skills():
    missing = [n for n in NAMES if not (SKILLS / n / "SKILL.md").exists()]
    if missing:
        fix(f"these skills are not beside this one: {', '.join(missing)}", ADD)
    else:
        ok(f"all {len(NAMES)} skills   {SKILLS}")


# ---------------------------------------------------------------- drawing

def draw(blender, size, first, last, extra, seconds):
    """Pictures of the example of blender-world. Returns (engine, seconds a picture) or None, and what was said."""
    world = SKILLS / "blender-world"
    out = Path(tempfile.mkdtemp(prefix="thekitiki-"))
    cmd = [sys.executable, str(world / "scripts/launch.py"), "run_scene", str(world / "examples/borewell.py"), "--seconds", "6",
           "--range", str(first), str(last), "--size", size, "--out", str(out), *extra]
    try:
        text = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=seconds,
                              env={**os.environ, "BLENDER": blender}).stdout
    except subprocess.TimeoutExpired:
        return None, f"not finished after {seconds // 60} minutes"
    finally:
        drawn = list(out.glob("f*.png"))
        shutil.rmtree(out, ignore_errors=True)
    each = re.findall(r"drawn, ([\d.]+) s each", text)
    if not each or not drawn:
        return None, "\n".join(text.strip().splitlines()[-6:])
    return ("eevee" if "ENGINE EEVEE works" in text else "cycles", float(each[-1])), text


def chip(blender):
    if MAC:                                         # Blender only says "Metal" there
        return (said([SYSCTL, "-n", "machdep.cpu.brand_string"]) or "").strip()
    text = said([blender, "--background", "--factory-startup", "--python-expr",
                 "import gpu; gpu.init(); print('CHIP', gpu.platform.renderer_get(), gpu.platform.backend_type_get())"]) or ""
    found = re.search(r"^CHIP (.+)", text, re.M)
    return found[1].strip() if found else ""


def hours(seconds):
    if seconds < 90:
        return "a minute"
    if seconds < 5400:
        return f"{seconds / 60:.0f} minutes"
    if seconds < 48 * 3600:
        return f"{seconds / 3600:.{0 if seconds > 36000 else 1}f} hours"
    return f"{seconds / 86400:.0f} days"


def test_picture(blender, extra):
    """Draw, say what drew it and what a film would take. Returns (engine, seconds for a small picture) or None."""
    if not (SKILLS / "blender-world" / "scripts" / "launch.py").exists():
        note("no test picture: it needs the skill blender-world")
        return None
    print("        drawing a test picture; the first time this takes one to several minutes ...", flush=True)
    began = time.time()
    got, text = draw(blender, "preview", 72, 72, ["--samples", str(PROBE), *extra], 1200)
    if not got:
        how = library_fix(text)
        if not how:
            if "cycles" in extra or "Cycles on the processor" in text:
                how = "the processor was already selected. Check the Blender error above and the version in references/setup.md"
            else:
                how = "try --engine cycles to skip the graphics chip and draw on the processor"
        fix("Blender starts but does not draw: " + text.replace("\n", "\n        "), how)
        return None
    engine, each = got
    if engine == "cycles":
        ok(f"Blender draws here, on the processor: {each:.0f} s for a very rough small picture, {time.time() - began:.0f} s with loading")
        note("no graphics chip was used, so films take long on this computer. What to do then: references/computer-and-cost.md")
        print(f"        a 60-second film ({PICTURES} pictures): rough about {hours(PICTURES * each)} (with --samples {PROBE}), "
              f"full size about {hours(PICTURES * each * FULL_CPU)} (with --samples 32)")
        return got
    name = chip(blender)
    # the first picture prepares the surfaces; the ones after it say how fast this computer is
    small, _ = draw(blender, "preview", 72, 76, extra, 1200)
    big, _ = draw(blender, "full", 72, 75, extra, 1800)
    ok(f"Blender draws here, with the graphics chip ({name or 'name unknown'})")
    if re.search(r"llvmpipe|softpipe|swiftshader|basic render", name, re.I):
        note("this 'graphics chip' is a program on the processor: expect it to be slow, and install the maker's driver if there is a real chip")
    if small and big:
        print(f"        {small[1]:.1f} s for a small picture, {big[1]:.1f} s at full size")
        print(f"        a 60-second film ({PICTURES} pictures): rough about {hours(PICTURES * small[1])}, full size about {hours(PICTURES * big[1])}")
        print("        your own scene can take half or three times that; draw one of its pictures before you believe a number")
    return small or got


# ---------------------------------------------------------------- the first small film

LINES = [("All morning, only soil and sand.", .2, 1.7), ("Then rock, and the drill slows down.", 1.8, 3.0),
         ("Then a crack.", 3.05, 3.75), ("Old rain stands in it, and it climbs the pipe by itself.", 3.95, 5.9)]
SHOTS = [("s01", 0., 2., "The pipe turns and sinks through soil and sand.", "Sinks with the bit.", "Is there anything below but stone?"),
         ("s02", 2., 4., "The bit grinds through rock and breaks into a crack.", "Goes on down and closer.", "Will the water come up?"),
         ("s03", 4., 6., "Water runs in and climbs the open half of the pipe.", "Drifts up with the water.", "How far does it come by itself?")]


def hum(file):
    """Six seconds of a soft drill in place of a voice, made here, so that nothing has to be spoken or paid."""
    import array
    import math
    rate = 48000
    tone = array.array("h", (int(2600 * min(1, t / 9600, (6 * rate - t) / 9600) * (math.sin(t * 2 * math.pi * 70 / rate) + .5 * math.sin(t * 2 * math.pi * 141 / rate))
                                 * (.7 + .3 * math.sin(t * 2 * math.pi * 3 / rate))) for t in range(6 * rate)))
    if sys.byteorder == "big":
        tone.byteswap()
    with wave.open(str(file), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(tone.tobytes())


def first_film(blender, ffmpeg, drawn, threads):
    engine, each = drawn
    builder, folder = SKILLS / "film-build" / "scripts" / "film.py", Path.cwd() / "films" / "first-film"
    if not builder.exists():
        fix("the small film needs the skill film-build", ADD)
        return
    done = folder / "brief.json"
    if folder.is_symlink() or (folder.exists() and (not folder.is_dir() or any(folder.iterdir()))):
        try:
            brief = json.loads(done.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            brief = None
        if folder.is_symlink() or done.is_symlink() or not isinstance(brief, dict) or brief.get("thekitiki_demo") is not True:
            fix(f"{folder} is not a demo from The Kitiki. Nothing was changed.", "Run the demo from a different working folder.")
            return
        fps = brief["fps"]
    else:
        fps = next((f for f in (24, 12, 6, 4) if 6 * f * each < 1200), 2)
        folder.mkdir(parents=True, exist_ok=True)
        words = [dict(i=i, text=t, start=a, end=b) for i, (t, a, b) in enumerate(LINES, 1)]
        shots = [dict(id=i, start=a, end=b, joins="cut" if a == 0 else "runs on", shows=s, camera=c, waits_for=w,
                      events=[dict(at=a + 1, what="the drill or the water goes on")]) for i, a, b, s, c, w in SHOTS]
        for name, content in (("timing.json", dict(seconds=6.0, lines=words)),
                              ("shots.json", dict(fps=fps, size=[1080, 1920], timing="timing.json", scene="world.py", shots=shots)),
                              ("facts.json", dict(claims=[]))):
            (folder / name).write_text(json.dumps(content, indent=1), encoding="utf-8")
        (folder / "script.txt").write_text("\n".join(t for t, _, _ in LINES) + "\n", encoding="utf-8")
        shutil.copyfile(SKILLS / "blender-world" / "examples" / "borewell.py", folder / "world.py")
        hum(folder / "voice.wav")
        done.write_text(json.dumps(dict(thekitiki_demo=True, topic="How a drill finds water: the test film of the doctor", language="English", seconds=6, viewer="you",
                                        voice="made", size=[1080, 1920], fps=fps, avoid=[], wish="see that everything works"), indent=1), encoding="utf-8")
    print(f"\nA first small film: {6 * fps} pictures, about {hours(6 * fps * each)}. It can be stopped; the same command goes on.", flush=True)
    if fps < 24:
        note(f"only {fps} pictures a second, so that you do not wait for hours: it moves in steps, and fast things are blurred")
    how = (["--engine", "cycles", "--samples", str(PROBE)] if engine == "cycles" else []) + (["--threads", str(threads)] if threads else [])
    code = subprocess.run([sys.executable, str(builder), "rough", str(folder), *how], env={**os.environ, "BLENDER": blender, "FFMPEG": ffmpeg}).returncode
    film = folder / "rough.mp4"
    if code or not film.exists():
        fix("the small film was not finished; the lines above say why", "repair that and run the same command again")
        return
    print(f"\n[ok]    Your first film is ready: {film}\n        Open it and look. It has a hum instead of a voice.")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")            # an old Windows terminal must not stop at a letter it cannot show
    ap = argparse.ArgumentParser(prog="doctor.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-draw", action="store_true", help="only look")
    ap.add_argument("--film", action="store_true", help="make a first small film as well")
    ap.add_argument("--anyway", action="store_true", help="draw although memory is short or the computer busy")
    ap.add_argument("--engine", choices=("auto", "cycles"), default="auto", help="cycles: draw on the processor")
    ap.add_argument("--threads", type=int, default=0, help="processor threads for cycles; 0 is all")
    a = ap.parse_args()
    system = f"Windows {platform.release()}" if WIN else f"macOS {platform.mac_ver()[0]}" if MAC else f"Linux ({platform.freedesktop_os_release().get('PRETTY_NAME', '')})" \
        if hasattr(platform, "freedesktop_os_release") and Path("/etc/os-release").exists() else platform.system()
    print(f"The Kitiki doctor on {system}, {platform.machine()}\n")
    look_python()
    blender, ffmpeg = look_blender(), look_ffmpeg()
    look_disk(Path.cwd())
    crowded = look_room()
    look_skills()

    drawn = None
    if a.no_draw or not blender:
        if crowded:
            note(f"right now this computer is {crowded}: close other programs before you draw")
    elif crowded and not a.anyway:
        note(f"no test picture now: this computer is {crowded}, and drawing would take for ever\n"
             "        -> close other programs and run this again, or add --anyway")
    else:
        extra = (["--engine", "cycles"] if a.engine == "cycles" else []) + (["--threads", str(a.threads)] if a.threads else [])
        drawn = test_picture(blender[0], extra)
        if drawn and crowded:
            note("these times were measured on a busy computer; when it is quiet they are shorter")
    if a.film:
        if drawn and ffmpeg and not broken:
            first_film(blender[0], ffmpeg, drawn, a.threads)
        else:
            print("\nNo small film yet: it needs everything above in order, and a test picture.")

    print()
    if broken:
        print(f"{len(broken)} to repair, see [FIX] above. Nothing was installed: these commands change the computer, so ask the person first.")
        return 1
    if not drawn:
        print("Everything is there. Whether Blender can draw here was not tried.")
        return 2
    print("Ready." + ("" if a.film else " Run this command again with --film for a first small film."))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("\nStopped. Run the same command to go on.")
    except BrokenPipeError:                                  # its output was cut off by "| head"
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)
