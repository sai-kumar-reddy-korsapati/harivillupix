# SPDX-License-Identifier: GPL-3.0-or-later
"""Lay a film out as sheets one can read, and let the machine name what it can. Needs ffmpeg and Python 3.9+
(numpy: from this Python if it has it, else from Blender's own).

  python look.py rough.mp4                              whole film: review/sheets/*.jpg, lines.txt, review/checks.json
  python look.py rough.mp4 --from 67 --to 69            every picture of a passage (review/near-67.00-69.00-1.png ...)
  python look.py new.mp4 --pair old.mp4 --from 67 --to 69    old and new at the same seconds, as A and B in a drawn order

timing.json and voice.wav are taken from the folder of the film when they are there.
Exit code: 0 nothing found, 3 findings, 1 it could not work.
"""
import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import numpy as np
except ImportError:
    np = None

# Limits. "measured": on our own films, see references/checks.md; "planted": only tried on faults we
# put in ourselves; "chosen": a sensible value nobody tested.
POP_PATCH, POP_TWO, POP_CALM = 60, 60, 9            # measured  a patch jumps by this much (of 255) and back, for one picture or for two; the rest of the picture moves less than this
POP_STIR = .45                         # measured  and the place itself is this much quieter just before and just after
POP_WHOLE = 12                         # planted  this much change over the whole picture, and back
FLAT = 14                              # chosen    brightest minus darkest: a picture of one tone
DARK, DARK_AREA, DARK_LAST = 40, .60, .4        # measured  darker than 40 of 255 on 60 % of the picture for 0.4 s
FILM_MEAN, SECOND_DARK, DARK_SHARE = 80, 50, .15       # measured, few films
STILL_MEAN, STILL_MAX, STILL_LAST = .4, 7, .9   # measured  no visible change for this many seconds
AGAIN_LAST = 1.0                       # planted  seconds shown again
LATE, LATE_ROUGHLY = .12, .25          # measured  with voice.wav; from timing.json alone
HOLE_DB, HOLE_LAST = -75, .4           # chosen
LOUD, LOUD_OFF, PEAK = -14, 2, -.1     # chosen    LUFS, what phone platforms commonly play at
STEP = .02                             # seconds between two loudness values

FONT = {"0": "0E11131519110E", "1": "040C040404040E", "2": "0E11010204081F", "3": "1F02040201110E", "4": "02060A121F0202",
        "5": "1F101E0101110E", "6": "0608101E11110E", "7": "1F010204080808", "8": "0E11110E11110E", "9": "0E11110F01020C",
        ".": "00000000000C0C", "A": "0E11111F111111", "B": "1E11111E11111E", "L": "1010101010101F", " ": "00000000000000"}


class Trouble(Exception):
    pass


# ---------- numpy from Blender ----------

def through_blender():
    """Run this same file inside Blender, whose Python has numpy."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from blender import find
    path = find()
    if not path:
        sys.exit("This needs numpy. Either install it (python -m pip install numpy) or install Blender, whose Python has it "
                 "(https://www.blender.org/download/, or set BLENDER to its full path).")
    cmd = [path, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(Path(__file__).resolve()), "--", *sys.argv[1:]]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as p:
        for line in p.stdout:
            if not re.match(r"(Blender |\s*$|\d\d:\d\d\.\d+ )", line):
                print(line, end="", flush=True)
    return p.returncode


# ---------- reading the film ----------

def ffmpeg():
    path = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not path or not (shutil.which(path) or Path(path).is_file()):
        raise Trouble("ffmpeg not found. Install it (https://ffmpeg.org/download.html) or set FFMPEG to its full path.")
    return path


def run(*args, fine=False, data=None):
    p = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin" if data is None else "-y", *map(str, args)], input=data, capture_output=True,
                       **({"stdin": subprocess.DEVNULL} if data is None else {}))
    if p.returncode and not fine:
        said = p.stderr.decode("utf-8", "replace").strip().splitlines()
        raise Trouble("ffmpeg could not do it: " + (said[-1] if said else "no message"))
    return p


class Film:
    """Size, frame rate and sound of a film, read from what ffmpeg says about it, so that ffprobe is not needed."""

    def __init__(self, path):
        self.path = Path(path)
        if not self.path.is_file():
            raise Trouble(f"{path} does not exist")
        said = run("-i", self.path, fine=True).stderr.decode("utf-8", "replace")
        video = re.search(r"Stream #.*Video: .*", said)
        size = re.search(r"[ ,](\d{2,5})x(\d{2,5})[ ,\n]", video[0] + "\n") if video else None
        if not size:
            raise Trouble(f"{path} has no picture that ffmpeg can read")
        self.w, self.h = int(size[1]), int(size[2])
        turn = re.search(r"rotation of (-?[\d.]+) degrees", said)          # a phone film: stored lying, shown upright
        if turn and round(abs(float(turn[1]))) % 180 == 90:
            self.w, self.h = self.h, self.w
        rate = re.search(r"([\d.]+)(k?) fps", video[0])
        tbr = re.search(r"([\d.]+)(k?) tbr", video[0])
        rate, tbr = [float(m[1]) * (1000 if m[2] else 1) if m else 0 for m in (rate, tbr)]
        self.fps = rate or tbr or 24.
        for exact in (24000 / 1001, 30000 / 1001, 60000 / 1001):
            if abs(self.fps - exact) < .006:
                self.fps = exact
        self.uneven = bool(rate and tbr and abs(rate - tbr) > .02 * rate)  # pictures of unequal length: lay them on an even clock first
        self.sound = bool(re.search(r"Stream #.*Audio: ", said))
        long = re.search(r"Duration: (\d+):(\d+):([\d.]+)", said)
        self.long = int(long[1]) * 3600 + int(long[2]) * 60 + float(long[3]) if long else 0

    def even(self):
        return f"fps={self.fps:.6f}," if self.uneven else ""

    def grab(self, w, h, colour="rgb24", first=0, last=None, every=None):
        """Pictures first..last (counted from 0) as one array; every=6 takes six a second, each the picture that shows that very moment."""
        what, jump = self.even(), []
        if first and not self.uneven:                                     # half a picture early, so that the first one that comes is the one asked for
            jump, last, first = ["-ss", f"{(first - .5) / self.fps:.6f}"], None if last is None else last - first, 0
        if first or last is not None:
            what += f"trim=start_frame={first}" + (f":end_frame={last + 1}" if last is not None else "") + ","
        if every:
            r = f"{every / self.fps:.9f}"
            what += f"select='eq(n,0)+gt(floor(n*{r}+0.0001),floor((n-1)*{r}+0.0001))',"
        raw = run("-v", "error", "-threads", "2", *jump, "-i", self.path, "-an", "-sn", "-vf", f"{what}scale={w}:{h}:flags=area,format={colour}",
                  "-fps_mode", "passthrough", "-f", "rawvideo", "-").stdout
        shape = (-1, h, w, 3) if colour == "rgb24" else (-1, h, w)
        return np.frombuffer(raw, np.uint8).reshape(shape)

    def picks(self, count, every):
        return [int(np.ceil((k - .0001) * self.fps / every)) if k else 0 for k in range(count)]


def envelope(path):
    """Loudness of the speech band in dB, every 0.02 s; -96 is digital silence. A sound track that starts late is filled up in front."""
    raw = run("-v", "error", "-i", path, "-vn", "-af", "aresample=8000:async=1:first_pts=0,highpass=f=200", "-ac", "1", "-f", "s16le", "-").stdout
    a = np.frombuffer(raw[:len(raw) // 2 * 2], np.int16).astype(np.float32) / 32768
    n = int(8000 * STEP)
    a = a[:len(a) // n * n].reshape(-1, n)
    return np.maximum(10 * np.log10((a ** 2).mean(1) + 1e-12), -96)


# ---------- sheets ----------

def write(page, letters, x, y, colour, size=2):
    for ch in letters:
        rows = bytes.fromhex(FONT[ch])
        for r, bits in enumerate(rows):
            for c in range(5):
                if bits >> (4 - c) & 1:
                    page[y + r * size:y + (r + 1) * size, x + c * size:x + (c + 1) * size] = colour
        x += 6 * size


def save(page, path):
    """Under a side name first: a half-written sheet never stands under its final name."""
    path.parent.mkdir(parents=True, exist_ok=True)
    side = path.with_name(path.stem + ".part" + path.suffix)
    h, w = page.shape[:2]
    more = [] if path.suffix == ".png" else ["-q:v", "3", "-pix_fmt", "yuvj420p"]
    run("-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-", "-frames:v", "1", *more, side, data=page.tobytes())
    os.replace(side, path)


def cell(film):
    """Size of one picture on a sheet, and how many stand in a row."""
    k = 356 / max(film.w, film.h)
    w, h = max(2, round(film.w * k / 2) * 2), max(2, round(film.h * k / 2) * 2)
    return w, h, 6 if w <= h else 3


def sheet(pictures, marks, across):
    """marks: for each picture (second, spoken line or None, letter or '')."""
    n, h, w = pictures.shape[:3]
    page = np.full((-(-n // across) * (h + 20), across * (w + 4), 3), 12, np.uint8)
    for i, (p, (t, line, letter)) in enumerate(zip(pictures, marks)):
        x, y = i % across * (w + 4), i // across * (h + 20)
        page[y + 18:y + 18 + h, x:x + w] = p
        write(page, f"{letter + ' ' if letter else ''}{t:.2f}", x + 2, y + 2, (255, 230, 90))
        if line:
            tag = f"L{line}"
            write(page, tag, x + w - 12 * len(tag), y + 2, (120, 200, 255))
    return page


def line_at(lines, t):
    return next((x["i"] for x in lines if x["start"] <= t <= x["end"]), None)


def whole(film, lines, out):
    """Six pictures a second, a second in each row, four seconds on a sheet."""
    w, h, across = cell(film)
    small = film.grab(w, h, every=6)
    times = [n / film.fps for n in film.picks(len(small), 6)]
    room, folder, index = 24 if across == 6 else 18, out / "sheets", []
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("sheet-*"):
        old.unlink()
    for s, k in enumerate(range(0, len(small), room), 1):
        ts = times[k:k + room]
        name = f"sheet-{s:02d}.jpg"
        save(sheet(small[k:k + room], [(t, line_at(lines, t), "") for t in ts], across), folder / name)
        index.append(f"{name}   {ts[0]:.2f} to {ts[-1]:.2f} s")
        for x in lines:
            if x["end"] >= ts[0] and x["start"] <= ts[-1] + 1 / 6:
                index.append(f"   L{x['i']}  {x['start']:.2f} to {x['end']:.2f}  {x['text']}")
                if x.get("words"):
                    index.append("       " + "  ".join(f"{v['start']:.1f} {v['word']}" for v in x["words"]))
    if not lines:
        index.append("(no timing.json: nobody knows here what is spoken when)")
    (folder / "lines.txt").write_text("\n".join(index) + "\n", encoding="utf-8")
    return s, len(small)


def near(film, a, b, rate, lines, path, one):
    """A passage: every picture of it, 24 on a sheet. With one=True a single sheet, thinned evenly when the passage is longer."""
    first, last = max(0, round(a * film.fps)), max(0, round(b * film.fps))
    w, h, across = cell(film)
    got = film.grab(w, h, first=first, last=last)
    if not len(got):
        raise Trouble(f"the film has no pictures between {a:g} and {b:g} s; it is {film.long:.1f} s long")
    room = 24 if across == 6 else 18
    step = max(1, round(film.fps / rate) if rate else 1, -(-len(got) // room) if one else 1)
    got = got[::step]
    if len(got) > 5 * room:
        raise Trouble(f"{len(got)} pictures are too many to look at; take a shorter passage, or fewer pictures with --rate 6")
    marks = [((first + k * step) / film.fps, line_at(lines, (first + k * step) / film.fps), "") for k in range(len(got))]
    paths = [path if len(got) <= room else path.with_name(f"{path.stem}-{k // room + 1}{path.suffix}") for k in range(0, len(got), room)]
    for p, k in zip(paths, range(0, len(got), room)):
        save(sheet(got[k:k + room], marks[k:k + room], across), p)
    return paths, len(got), step


def pair(new, old, a, b, out):
    """Six moments of the passage, one version above the other. Which is which stands only in the key file."""
    films = [new, old]
    random.SystemRandom().shuffle(films)
    w, h, across = cell(new)
    count = 12
    times = [a + (b - a) * k / (count - 1) for k in range(count)]
    rows = []
    for f in films:
        first, last = round(a * f.fps), round(b * f.fps)
        got = f.grab(w, h, first=first, last=last)
        if not len(got):
            raise Trouble(f"{f.path.name} has no pictures between {a:g} and {b:g} s; it is {f.long:.1f} s long")
        rows.append(got[[min(len(got) - 1, round(t * f.fps) - first) for t in times]])
    pictures, marks = [], []
    for k in range(0, count, across):
        for letter, got in zip("AB", rows):
            pictures += list(got[k:k + across])
            marks += [(t, None, letter) for t in times[k:k + across]]
    name = f"pair-{a:.2f}-{b:.2f}"
    save(sheet(np.stack(pictures), marks, across), out / f"{name}.png")
    (out / f"{name}.key.json").write_text(json.dumps({"A": str(films[0].path), "B": str(films[1].path)}, indent=1), encoding="utf-8")
    return out / f"{name}.png", out / f"{name}.key.json"


# ---------- machine checks ----------

def runs(flag, least=1):
    edge = np.flatnonzero(np.diff(np.r_[0, np.asarray(flag, np.int8), 0]))
    return [(a, b) for a, b in zip(edge[::2], edge[1::2]) if b - a >= least]          # b is one past the last


def place(row, col, rows, cols):
    v = ("upper", "middle", "lower")[min(2, int(row * 3 / rows))]
    u = ("left", "centre", "right")[min(2, int(col * 3 / cols))]
    return "centre" if (v, u) == ("middle", "centre") else f"{v} {u}"


def picture_checks(film, out):
    """Everything that can be told from the pictures alone, on small grey copies."""
    k = 192 / max(film.w, film.h)
    w, h = [max(4, round(v * k / 12)) * 12 for v in (film.w, film.h)]
    rgb = film.grab(w, h)
    x = np.concatenate([(rgb[i:i + 200] @ np.array([.299, .587, .114], np.float32)).round().astype(np.uint8) for i in range(0, len(rgb), 200)] or [rgb[..., 0]])
    colour = np.concatenate([rgb[i:i + 200].reshape(-1, h // 12, 12, w // 12, 12, 3).mean((2, 4), dtype=np.float32) for i in range(0, len(rgb), 200)] or [rgb])
    del rgb
    n, fps = len(x), film.fps
    if n < 3:
        raise Trouble(f"{film.path.name} has only {n} pictures")
    say = lambda check, a, b, what, bad="fix", where="whole picture", sure=False: out.append(
        {"check": check, "from": round(float(a), 2), "to": round(float(b), 2), "where": where, "what": what, "bad": bad, "confirmed": sure})
    part = lambda f: np.concatenate([f(x[i:i + 200].astype(np.float32)) for i in range(0, n, 200)])
    tiles = part(lambda f: f.reshape(len(f), h // 12, 12, w // 12, 12).mean((2, 4)))
    texture = part(lambda f: (f.reshape(len(f), h // 12, 12, w // 12, 12).std((2, 4)) > 6).mean((1, 2)))
    black = part(lambda f: (f < DARK).mean((1, 2)))
    half = part(lambda f: f.reshape(len(f), h // 2, 2, w // 2, 2).mean((2, 4))).reshape(n, -1)
    light = tiles.mean((1, 2))
    span = part(lambda f: np.ptp(np.percentile(f, (1, 99), axis=(1, 2)), axis=0))

    empty = span < FLAT
    for a, b in runs(empty):
        dark = light[a:b].mean() < DARK
        say("black" if dark else "blank", a / fps, b / fps, f"{'black' if dark else 'blank'} for {(b - a) / fps:.2f} s ({b - a} pictures)",
            "note" if b == n and (b - a) / fps < .6 else "fix", sure=True)

    held = (np.concatenate([abs(half[i + 1:i + 201] - half[i:i + 200][:len(half[i + 1:i + 201])]).max(1) for i in range(0, n - 1, 200)]) < 3).mean() > .3     # each picture stands twice
    pops = {}
    for long in (1, 2):                                                   # the odd picture stays for one or two frames
        for t in range(1, n - long):
            a, m, b = colour[t - 1], colour[t:t + long].mean(0), colour[t + long]
            moved, out_by, sides = abs(m - a), np.minimum(abs(m - a), abs(m - b)), abs(a - b)
            odd, change = (out_by - 1.6 * sides).max(2), out_by.max(2)    # the strongest of red, green and blue
            top = int(odd.argmax())
            patch = np.median(moved) < POP_CALM and odd.flat[top] > (POP_PATCH if long == 1 else POP_TWO) and not (long == 2 and held)
            if patch:                                                     # something large that sweeps past is no pop: is the place quiet before and after?
                r, c = divmod(top, w // 12)
                around = np.s_[max(0, r - 2):r + 3, max(0, c - 2):c + 3]
                stir = [abs(colour[i] - colour[j])[around].max() for i, j in ((t - 1, max(0, t - 3)), (t + long, min(n - 1, t + long + 2)))]
                patch = max(stir) < POP_STIR * change.flat[top]
            all_ = out_by.mean() > POP_WHOLE and sides.mean() < .25 * out_by.mean()
            force = float(odd.flat[top]) + (1000 if all_ else 0)
            if (patch or all_) and force > pops.get(t, (0,))[0]:
                pops[t] = (force, long, "whole picture" if all_ else place(*divmod(top, w // 12), h // 12, w // 12))
    kept = []
    for t, (force, long, where) in sorted(pops.items(), key=lambda p: (-p[1][0], p[1][1])):       # one name for one event: the strongest
        if all(abs(t - q) > 2 for q in kept) and not empty[t:t + long].any():
            say("pop", t / fps, (t + long) / fps, f"{'one picture' if long == 1 else 'two pictures'} unlike those before and after", where=where)
        kept.append(t)

    poor = (black > DARK_AREA) & ~empty
    for a, b in runs(poor, round(DARK_LAST * fps)):
        say("dark", a / fps, b / fps, f"{black[a:b].max() * 100:.0f} % of the picture nearly black at the worst moment; a phone shows next to nothing",
            "fix" if black[a:b].max() > .9 else "note")
    for a, b in runs((texture < .2) & ~poor & ~empty, round(DARK_LAST * fps)):
        say("nothing to see", a / fps, b / fps, f"only {texture[a:b].min() * 100:.0f} % of the picture shows anything but one flat tone", "note")
    seconds = np.array([light[int(i * fps):int((i + 1) * fps)].mean() for i in range(max(1, int(n / fps)))])
    if light.mean() < FILM_MEAN or (seconds < SECOND_DARK).mean() > DARK_SHARE:
        say("dark film", 0, n / fps, f"mean brightness {light.mean():.0f} of 255, {(seconds < SECOND_DARK).mean() * 100:.0f} % of the seconds are dark", "note")

    still, a = [], 0
    for i in range(1, n + 1):
        d = abs(half[i] - half[a]) if i < n else None
        if d is None or d.mean() > STILL_MEAN or d.max() > STILL_MAX:
            if i - a >= STILL_LAST * fps and not empty[a]:
                still.append((a, i))
                say("frozen", a / fps, i / fps, f"nothing moves for {(i - a) / fps:.1f} s", "note" if i == n else "fix")
            a = i
    again(half, fps, empty, still, say)
    return n, held


def again(half, fps, empty, still, say):
    """The same pictures shown twice. A slow shot also resembles itself, so the match must be far closer than what moved in between."""
    n, step = len(half), 2
    v = half[::step].astype(np.float32)
    v = v - v.mean(1, keepdims=True)
    sq = (v ** 2).mean(1)
    gap = np.sqrt(np.maximum(sq[:, None] + sq[None] - 2 * (v @ v.T) / v.shape[1], 0))         # how far picture i is from picture j
    out_of = empty[::step].copy()
    for a, b in still:
        out_of[a // step:-(-b // step)] = True
    contrast, least, found = np.sqrt(sq), int(AGAIN_LAST * fps / step), []
    for d in range(max(2, int(.5 * fps / step)), len(v)):
        g = np.diagonal(gap, d)
        i = np.arange(len(g))
        moved = np.maximum(gap[i, i + d // 2], np.maximum(gap[i, np.minimum(i + 3, len(v) - 1)], 0))
        same = (g < 1.2) & (g < .3 * moved) & (contrast[i] > 4) & ~out_of[i] & ~out_of[i + d]
        found += [(b - a, a, d, float(g[a:b].mean())) for a, b in runs(same, least)]
    kept = []
    for long, a, d, _ in sorted(found, key=lambda f: (-f[0], f[3])):
        if not any(a < q + m and q < a + long and abs(d - e) < 2 * fps / step for m, q, e in kept):
            kept.append((long, a, d))
            second = (a + d) * step / fps
            say("repeated", second, second + long * step / fps, f"these {long * step / fps:.1f} s were already shown at {a * step / fps:.2f} s")


def lag(voice, film):
    """[(second, seconds the film is behind, how sure 0..1)] by laying the voice's loudness over the film's."""
    size, reach, got = int(5 / STEP), int(1 / STEP), []
    voice, film = np.maximum(voice, -50), np.maximum(film, -50)
    for i in range(0, max(1, len(voice) - size + 1), int(3 / STEP)):
        x = voice[i:i + size]
        if x.std() < 3:
            continue
        x = x - x.mean()
        best = (0, 0)
        for d in range(-reach, reach + 1):
            y = film[i + d:i + d + size] if i + d >= 0 else ()
            if len(y) == len(x) and y.std() > .5:
                best = max(best, (float((x * (y - y.mean())).mean() / x.std() / y.std()), d))
        got.append((i * STEP, best[1] * STEP, best[0]))
    return got


def lag_roughly(lines, film):
    """The same from timing.json alone: where do the pauses between the lines fall? One value for the whole film."""
    t = np.arange(len(film)) * STEP
    spoken = np.zeros(len(film))
    for x in lines:
        spoken[(t >= x["start"]) & (t < x["end"])] = 1
    end = int(min(len(film), lines[-1]["end"] / STEP + 1 / STEP))
    level, reach, best = np.maximum(film, -50), int(1 / STEP), (0, 0)
    for d in range(-reach, reach + 1):
        a, b = max(0, d), min(end, end + d, len(film))
        x, y = spoken[a - d:b - d], level[a:b]
        if x.std() > 0 and y.std() > .5:
            best = max(best, (float(np.corrcoef(x, y)[0, 1]), d))
    return best[1] * STEP, best[0]


def sound_checks(film, lines, voice, out):
    say = lambda check, a, b, what, bad="fix", sure=True: out.append(
        {"check": check, "from": round(float(a), 2), "to": round(float(b), 2), "where": "sound", "what": what, "bad": bad, "confirmed": sure})
    if not film.sound:
        say("no sound", 0, film.long, "the film has no sound track", "stop")
        return ["voice against timing", "loudness"]
    level, left = envelope(film.path), []
    if not len(level) or level.max() < -60:
        say("no sound", 0, film.long, "the sound track is silent", "stop")
        return ["voice against timing", "loudness"]
    long = len(level) * STEP
    talk = lambda a, b: sum(max(0, min(b, x["end"]) - max(a, x["start"])) for x in lines)
    holes = [(a * STEP, b * STEP) for a, b in runs(level < HOLE_DB, int(HOLE_LAST / STEP)) if b * STEP < long - .6]
    for a, b in holes:
        if lines and talk(a, b) > .25:
            say("no sound", a, b, f"all sound is gone for {b - a:.2f} s while line {line_at(lines, (a + b) / 2) or '?'} should be heard", "stop")
        elif len(holes) <= 3 and a > .3:                                  # more: a film with no sound under the voice, where every pause is silent
            say("no sound", a, b, f"all sound is gone for {b - a:.2f} s")
    if voice:
        got = [g for g in lag(envelope(voice), level) if g[2] > .75]
        if got:
            middle = float(np.median([g[1] for g in got]))
            at, worst, _ = max(got, key=lambda g: abs(g[1]))
            if abs(middle) > LATE:
                say("voice", 0, long, f"the voice is {abs(middle):.2f} s {'late' if middle > 0 else 'early'} against voice.wav, in the whole film")
            elif abs(worst) > LATE:
                say("voice", at, at + 5, f"the voice is {abs(worst):.2f} s {'late' if worst > 0 else 'early'} here against voice.wav, but not in the rest", sure=False)
        else:
            left.append("voice against timing: voice.wav is not recognised in the film's sound (another recording, or very loud music)")
    elif lines:
        d, sure = lag_roughly(lines, level)
        if sure < .3:
            left.append("voice against timing: too little pause between the lines, or too loud a bed; put voice.wav beside the film")
        elif abs(d) > LATE_ROUGHLY:
            say("voice", 0, long, f"the voice is about {abs(d):.1f} s {'late' if d > 0 else 'early'} against timing.json", sure=False)
    else:
        left.append("voice against timing: no timing.json, no voice.wav")
    said = run("-i", film.path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-").stderr.decode("utf-8", "replace")
    said = said[said.rfind("Summary:"):]
    whole_, peak = [re.search(p, said) for p in (r"I:\s+(-?[\d.]+|-inf) LUFS", r"Peak:\s+(-?[\d.]+|-inf) dBFS")]
    if whole_ and abs(float(whole_[1]) - LOUD) > LOUD_OFF:
        say("loudness", 0, long, f"{whole_[1]} LUFS; aim at {LOUD}")
    if peak and float(peak[1]) > PEAK:
        say("loudness", 0, long, f"true peak {peak[1]} dB: it can crackle; limit to -1", "note")
    return left


def length_check(film, count, timing, out):
    if film.sound and not timing:
        return
    if not timing:
        return
    want = timing.get("seconds")
    say = lambda what, a, b: out.append({"check": "length", "from": round(a, 2), "to": round(b, 2), "where": "whole film", "what": what, "bad": "fix", "confirmed": True})
    has = count / film.fps
    if want and abs(count - want * film.fps) > 1.5:
        say(f"{count} pictures = {has:.2f} s at {film.fps:g} a second; timing.json says {want:.2f} s = {round(want * film.fps)} pictures", min(has, want), max(has, want))
    elif not want and timing["lines"] and has < timing["lines"][-1]["end"] - .05:
        say(f"the pictures end at {has:.2f} s, the last spoken line at {timing['lines'][-1]['end']:.2f} s", has, timing["lines"][-1]["end"])


def read_timing(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        for x in data["lines"]:
            x["i"], x["start"], x["end"], x["text"] = int(x["i"]), float(x["start"]), float(x["end"]), str(x["text"])
        return data
    except (ValueError, KeyError, TypeError) as e:
        raise Trouble(f"{path} is not a timing file ({type(e).__name__}: {e}); it needs lines with i, text, start and end")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--timing", help="timing.json; default: beside the film")
    ap.add_argument("--voice", help="the voice alone; default: voice.wav beside the film")
    ap.add_argument("--out", help="folder for what it writes; default: review/ beside the film")
    ap.add_argument("--from", dest="a", type=float, help="first second of a passage")
    ap.add_argument("--to", dest="b", type=float, help="last second of it")
    ap.add_argument("--rate", type=float, help="with --from: pictures a second instead of every picture")
    ap.add_argument("--save", help="with --from: put the passage on one sheet of this name (24 pictures at most, spread evenly)")
    ap.add_argument("--pair", metavar="OLD", help="with --from: compare with this older film, in a drawn order")
    ap.add_argument("--no-sheets", action="store_true", help="only the machine checks")
    q = ap.parse_args(argv)
    film = Film(q.film)
    home = film.path.absolute().parent
    out = Path(q.out) if q.out else home / "review"
    beside = lambda given, name: Path(given) if given else home / name if (home / name).is_file() else None
    timing_at, voice = beside(q.timing, "timing.json"), beside(q.voice, "voice.wav")
    for p in (timing_at, voice):
        if p and not p.is_file():
            raise Trouble(f"{p} does not exist")
    timing = read_timing(timing_at) if timing_at else None
    lines = timing["lines"] if timing else []

    if (q.a is None) != (q.b is None) or (q.a is not None and q.b < q.a) or (q.pair and q.a is None):
        raise Trouble("give both --from and --to, in film seconds, the smaller first")
    if q.pair:
        page, key = pair(film, Film(q.pair), q.a, q.b, out)
        print(f"{page}\nkey (do not show it to the one who compares): {key}")
        return 0
    if q.a is not None:
        path = Path(q.save) if q.save else out / f"near-{q.a:.2f}-{q.b:.2f}.png"
        if path.suffix.lower() not in (".png", ".jpg"):
            raise Trouble("--save needs a name that ends in .png or .jpg")
        paths, count, step = near(film, q.a, q.b, q.rate, lines, path, bool(q.save))
        print(*paths, sep="\n")
        print(f"{count} pictures, " + ("every one of the passage" if step == 1 else f"one of every {step}: what lasts a single picture may be missing"))
        return 0

    out.mkdir(parents=True, exist_ok=True)
    found = []
    count, held = picture_checks(film, found)
    left = sound_checks(film, lines, voice, found)
    length_check(film, count, timing, found)
    if held:
        left.append("pops of two pictures: every picture of this film stands twice (a preview at half the rate), so quick movement looks the same")
    if not timing:
        left.append("length: no timing.json to compare with")
    if film.uneven:
        left.append(f"the pictures of this file are not equally long; seconds are counted on an even clock of {film.fps:g} a second")
    order = {"stop": 0, "fix": 1, "note": 2}
    found.sort(key=lambda p: (order[p["bad"]], p["from"]))
    result = {"film": film.path.name, "seconds": round(count / film.fps, 3), "fps": round(film.fps, 3), "pictures": count, "found": found, "not_checked": left}
    side = out / "checks.part.json"
    side.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(side, out / "checks.json")
    print(f"{film.path.name}: {count} pictures, {count / film.fps:.2f} s, {film.w}x{film.h}")
    for p in found:
        print(f"{p['bad']:4} {p['from']:7.2f} to {p['to']:7.2f}  {p['check']}: {p['what']}" + ("" if p["where"] in ("sound", "whole picture", "whole film") else f" ({p['where']})"))
    for x in left:
        print("not checked:", x)
    if not found:
        print("The machine found nothing. That is a floor, not a review: it cannot see a wrong order, a missing thing or a hand through a wall.")
    if not q.no_sheets:
        s, k = whole(film, lines, out)
        print(f"{s} sheets, {k} pictures, and lines.txt in {out / 'sheets'}")
    return 3 if found else 0


if __name__ == "__main__":
    if np is None:
        sys.exit(through_blender())
    try:
        code = main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv and "--background" in sys.argv else sys.argv[1:])
    except (Trouble, OSError) as e:
        print("look.py:", e)
        code = 1
    sys.stdout.flush()
    sys.exit(code)
