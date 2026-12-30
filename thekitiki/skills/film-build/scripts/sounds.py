# SPDX-License-Identifier: GPL-3.0-or-later
"""Sound effects made by formula, and the mix of a film. Nothing is recorded, so nothing needs a licence.

  python sounds.py list                                        all names
  python sounds.py make thud wind --seconds 6 --out folder     WAV files to listen to
  python sounds.py mix films/x mix.wav                         voice.wav + sounds.json; film.py calls this

sounds.json is described in SKILL.md. Needs numpy; without it the script runs itself inside Blender, which has it.
"""
import argparse
import json
import subprocess
import sys
import wave
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import blender  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None

SR = 48000
HITS, BEDS = {}, {}


def hit(f):
    HITS[f.__name__] = f
    return f


def bed(f):
    BEDS[f.__name__] = f
    return f


# ---------------------------------------------------------------- pieces everything is made of

def clock(seconds):
    return np.arange(round(seconds * SR)) / SR


def even(x):
    return x / max(1e-12, np.sqrt(np.mean(x * x)))


def noise(r, seconds, low, high):
    """Noise between two frequencies, loudness 1."""
    n = round(seconds * SR)
    f = np.fft.rfftfreq(n, 1 / SR)
    gain = 1 / np.sqrt((1 + (low / np.maximum(f, .01)) ** 6) * (1 + (f / high) ** 6))
    return even(np.fft.irfft(np.fft.rfft(r.standard_normal(n)) * gain, n))


def sway(r, seconds, rate, depth):
    """A smooth random up and down round 1, about `rate` turns a second."""
    n = round(seconds * SR)
    k = max(4, int(seconds * rate) + 3)
    p = np.arange(n) * (k - 2) / max(n, 1)
    i = p.astype(int)
    m = (1 - np.cos((p - i) * np.pi)) / 2
    v = np.clip(r.standard_normal(k), -2, 2)
    return np.exp(depth * (v[i] * (1 - m) + v[i + 1] * m))


def ring(r, freqs, decays, amounts, seconds, bend=0.):
    """A struck thing: its own notes, each dying away in its own time."""
    t = clock(seconds)
    x = np.zeros(len(t))
    for f, d, a in zip(freqs, decays, amounts):
        x += a * np.sin(2 * np.pi * f * (t + bend * .02 * (1 - np.exp(-t / .02))) + r.random() * 6.28) * np.exp(-t / d)
    return x * np.minimum(1, t / .0004)


def tick(r, fall, low, high):
    t = clock(fall * 7)
    return noise(r, len(t) / SR, low, high) * np.exp(-t / fall) * np.minimum(1, t / .0002)


def put(out, x, at, gain=1., pan=0.):
    i = round(at * SR)
    x = x[:max(0, len(out) - i)]
    a = (pan + 1) * np.pi / 4
    out[i:i + len(x), 0] += x * gain * np.cos(a) * 1.414
    out[i:i + len(x), 1] += x * gain * np.sin(a) * 1.414


def empty(seconds):
    return np.zeros((round(seconds * SR), 2))


def grains(r, out, many, when, low, high, fall, gain):
    """Small knocks of many sizes: pebbles, sand, embers."""
    for _ in range(many):
        f = low * (high / low) ** r.random()
        d = fall * (low / f) ** .5
        put(out, ring(r, [f, f * r.uniform(1.6, 2.3)], [d, d * .6], [1, .5], d * 7), when(), gain * min(r.pareto(2.2) + .15, 5), r.uniform(-.7, .7))


def bubbles(r, out, many, when, low, high, gain):
    """Water is thousands of small ringing bubbles, each rising a little in pitch."""
    for _ in range(many):
        f = low * (high / low) ** (r.random() ** 1.5)
        d = 8 / (.13 * f + .0072 * f ** 1.5)
        t = clock(min(.2, d * 6))
        x = np.sin(2 * np.pi * f * t * (1 + .08 * r.random() * t / d)) * np.exp(-t / d) * np.minimum(1, t / .0015)
        put(out, x, when(), gain * min(r.pareto(1.8), 8) * (low / f) ** .4, r.uniform(-.8, .8))


def room(r, x, seconds=.5, wet=.22, dark=4500):
    """A few early echoes and a dark tail, so that a sound stands somewhere."""
    n = round(seconds * SR)
    out = np.concatenate([x, np.zeros((n, 2))])
    size = 1 << (len(out) + n).bit_length()
    for side in (0, 1):
        tail = noise(r, seconds, 180, dark) * np.exp(-6.9 * np.arange(n) / n)
        tail /= np.linalg.norm(tail)
        for at in (.009, .017, .026, .041):
            tail[int(at * r.uniform(.85, 1.15) * SR)] += .3
        out[:, side] += wet * np.fft.irfft(np.fft.rfft(out[:, side], size) * np.fft.rfft(tail, size), size)[:len(out)]
    return out


def two(x):
    return np.stack([x, x], 1)


# ---------------------------------------------------------------- one-off sounds; the blow is at 0 s unless it says otherwise

@hit
def thud(r):
    """something heavy set down on earth or wood"""
    x = empty(.5)
    put(x, ring(r, [74, 118, 196, 330], [.07, .055, .035, .02], [1, .8, .5, .25], .5, 1.), 0)
    put(x, tick(r, .010, 250, 3200), 0, .35)
    return room(r, x, .45, .28, 2600)


@hit
def boom(r):
    """a deep blow: a collapse, a thing much bigger than a person"""
    t = clock(1.7)
    x = np.sin(2 * np.pi * np.cumsum(38 + 62 * np.exp(-t / .07)) / SR) * np.exp(-t / .42) + noise(r, 1.7, 60, 700) * np.exp(-t / .09) * .5
    return room(r, two(np.tanh(x * 1.6)), 1.6, .4, 1800)


@hit
def clank(r):
    """steel on steel"""
    x = empty(1.2)
    y = ring(r, [318, 742, 1187, 1896, 2710, 3655, 5020, 6900], [.32, .26, .30, .20, .15, .10, .06, .04], [.6, .8, .7, .5, .4, .3, .2, .12], 1.2)
    put(x, y, 0)
    put(x, tick(r, .003, 800, 9000), 0, .9)
    put(x, y, .085, .3, .35)
    return room(r, x, .9, .28, 5500)


@hit
def stone(r):
    """stone or brick on stone, with a few crumbs"""
    x = empty(.6)
    put(x, ring(r, [190, 460, 980, 1720, 2900, 4300], [.05, .035, .028, .02, .013, .008], [1, .8, .55, .45, .3, .2], .4), 0)
    put(x, tick(r, .006, 900, 7000), 0, .6)
    grains(r, x, 26, lambda: .03 + min(r.exponential(.07), .4), 1200, 6500, .004, .15)
    return room(r, x, .6, .28, 4200)


@hit
def wood(r):
    """a knock on wood"""
    x = empty(.4)
    put(x, ring(r, [215, 480, 905, 1480, 2300], [.045, .04, .03, .018, .01], [1, .9, .6, .35, .2], .35), 0)
    put(x, tick(r, .003, 700, 5000), 0, .5)
    return room(r, x, .45, .25, 3800)


@hit
def crack(r):
    """rock, ice or a wall that breaks"""
    x = empty(1.4)
    for at, g, pan in ((0, 1, -.1), (.012, .6, .2), (.055, .5, -.4), (.13, .8, .1), (.142, .4, .4), (.24, .3, .5)):
        put(x, tick(r, .008, 700, 7500), at, g, pan)
        put(x, ring(r, [r.uniform(230, 340), r.uniform(640, 980), r.uniform(1500, 2300)], [.05, .03, .015], [1, .8, .5], .3), at, g, pan)
    grains(r, x, 130, lambda: .05 + min(r.gamma(2, .14), 1.2), 500, 4200, .008, .10)
    return room(r, x, .7, .24, 4200)


@hit
def debris(r):
    """crumbs and pebbles running down after a break"""
    x = empty(1.6)
    grains(r, x, 260, lambda: min(r.gamma(2, .18), 1.45), 480, 5200, .009, .3)
    return room(r, x, .5, .2, 4500)


@hit
def click(r):
    """a switch or a latch"""
    x = empty(.16)
    k = ring(r, [1750, 3400, 5900, 540], [.007, .005, .003, .012], [.7, .6, .4, .5], .08)
    put(x, k, 0)
    put(x, k, .062, .5)
    return room(r, x, .2, .12, 6000)


@hit
def pop(r):
    """a small round pop: a bubble, a thing that comes into being"""
    t = clock(.22)
    return room(r, two(np.sin(2 * np.pi * np.cumsum(330 + 420 * np.exp(-t / .018)) / SR) * np.exp(-t / .045) * np.minimum(1, t / .002)), .4, .2, 5000)


@hit
def drip(r):
    """one drop into standing water"""
    x = empty(.5)
    for at, f, g in ((0, 980, 1), (.13, 1430, .35)):
        t = clock(.16)
        put(x, np.sin(2 * np.pi * (f * t + 1.6 * f * t * t)) * np.exp(-t / .032) * np.minimum(1, t / .002), at, g, .1)
    return room(r, x, 1.1, .5, 5000)


@hit
def splash(r):
    """something falls into water"""
    x = empty(1.6)
    t = clock(1.6)
    for pan in (-.7, .7):
        put(x, noise(r, 1.6, 350, 7000) * np.minimum(1, t / .012) * (np.exp(-t / .10) + .25 * np.exp(-t / .4)), 0, .7, pan)
    bubbles(r, x, 500, lambda: .03 + min(r.exponential(.35), 1.4), 260, 2600, .16)
    return room(r, x, .5, .2, 5000)


@hit
def whoosh(r):
    """something rushes past; loudest at 0.40 s, so give it "shift": -0.4"""
    t = clock(.95)
    x = empty(.95)
    for low, high, g, centre, wide in ((116, 510, .9, .43, .15), (372, 1060, .8, .42, .12), (920, 2410, .6, .40, .10), (1840, 6420, .33, .39, .07)):
        for pan in (-.8, .8):
            z = t - centre - pan * .035
            put(x, noise(r, .95, low, high) * np.exp(-np.abs(z / np.where(z < 0, wide, wide * 1.6)) ** 1.5), 0, g, pan)
    return room(r, x * np.minimum(1, (.95 - t) / .1)[:, None], .4, .15, 5000)


# ---------------------------------------------------------------- places and machines: as long as you want

def layers(r, seconds, rows):
    x = empty(seconds)
    for low, high, g, rate, depth in rows:
        for pan in (-.8, .8):
            put(x, noise(r, seconds, low, high) * sway(r, seconds, rate, depth), 0, g, pan)
    return x


@bed
def wind(r, s):
    """wind round a corner"""
    return layers(r, s, ((84, 262, .33, .4, .4), (169, 497, .62, .5, .45), (360, 840, .5, .6, .5), (710, 1410, .3, .7, .55), (1220, 3060, .13, .9, .5)))


@bed
def water(r, s):
    """a stream, or water running in a pipe"""
    x = layers(r, s, ((115, 370, .10, 2, .16), (310, 880, .16, 4, .2), (710, 1820, .16, 7, .2), (1700, 4300, .10, 8, .2), (4200, 11000, .04, 16, .2)))
    bubbles(r, x, int(300 * s), lambda: r.random() * s, 380, 3200, .13)
    return x


@bed
def rain(r, s):
    """steady rain on ground and leaves"""
    x = layers(r, s, ((400, 2500, .25, 1, .12), (2000, 9500, .4, 1.5, .1)))
    grains(r, x, int(220 * s), lambda: r.random() * s, 900, 6500, .003, .12)
    return x


@bed
def crackle(r, s):
    """a wood fire"""
    x = layers(r, s, ((51, 144, .3, 5, .3), (96, 288, .35, 7, .3), (228, 900, .16, 9, .3), (980, 5000, .05, 12, .3)))
    grains(r, x, int(26 * s), lambda: r.random() * s, 700, 6500, .006, .8)
    return x


@bed
def sand(r, s):
    """sand, grain or gravel pouring"""
    x = layers(r, s, ((600, 2900, .22, 9, .15), (1700, 8800, .3, 9, .15)))
    grains(r, x, int(500 * s), lambda: r.random() * s, 900, 7500, .003, .12)
    return x


@bed
def steam(r, s):
    """steam or gas under pressure"""
    return layers(r, s, ((500, 1800, .2, 6, .1), (1500, 5200, .5, 8, .1), (4000, 12000, .4, 11, .1)))


@bed
def motor(r, s):
    """an electric motor with gears"""
    t = clock(s)
    turn = 2 * np.pi * np.cumsum(24.5 * sway(r, s, .8, .01)) / SR
    x = sum(a * np.sin(k * turn + p) for k, a, p in ((1, .3, 0), (2, .5, 1), (4, .55, 2), (6, .3, .5), (12, .22, 1.4), (17, .30, 2.2), (34, .13, .3), (51, .06, 1.9)))
    return two(x * (1 + .12 * np.sin(turn)) * np.minimum(1, t / .05)) * .5 + layers(r, s, ((300, 1400, .12, 5, .1), (1400, 5200, .07, 9, .1)))


@bed
def engine(r, s):
    """a slow diesel engine: a drill rig, a tractor, a pump"""
    n, push, clatter = round(s * SR), np.zeros(round(s * SR)), np.zeros(round(s * SR))
    at = 0.
    while at < s - .01:
        i, g = int(at * SR), np.exp(.13 * r.standard_normal())
        push[i] += g
        clatter[min(n - 1, i + int(.004 * SR))] += g * r.uniform(.6, 1.3)
        at += (60 / 900) * (1 + .013 * r.standard_normal())                 # 900 firings a minute, never quite even
    k = clock(.12)
    pipe = ((k / .006) * np.exp(1 - k / .006) - .42 * (k / .019) * np.exp(1 - k / .019)) + .5 * ring(r, [58, 171, 288, 402], [.05, .035, .025, .02], [1, .8, .5, .3], .12)
    hard = ring(r, [980, 1840, 3100], [.004, .003, .002], [1, .8, .5], .03)
    size = 1 << (n + SR).bit_length()
    x = np.fft.irfft(np.fft.rfft(push, size) * np.fft.rfft(pipe, size), size)[:n] + .16 * np.fft.irfft(np.fft.rfft(clatter, size) * np.fft.rfft(hard, size), size)[:n]
    return two(np.tanh(even(x) * .7)) + layers(r, s, ((120, 900, .10, 6, .15), (900, 3500, .04, 9, .15)))


@bed
def drill(r, s):
    """a drill bit grinding through stone"""
    t = clock(s)
    turn = 2 * np.pi * np.cumsum(2.3 * sway(r, s, 1, .06)) / SR
    x = layers(r, s, ((90, 420, .5, 9, .25), (380, 1500, .4, 13, .3), (1400, 6000, .22, 17, .35)))
    x *= (1 + .4 * np.sin(turn) + .2 * np.sin(3 * turn + 1))[:, None]
    grains(r, x, int(90 * s), lambda: r.random() * s, 400, 3500, .008, .25)
    return x * np.minimum(1, t / .04)[:, None]


@bed
def hum(r, s):
    """a transformer or a refrigerator"""
    t = clock(s)
    x = sum(a * np.sin(2 * np.pi * 50 * k * t + p) for k, a, p in ((2, 1, 0), (4, .4, 1), (6, .22, 2), (8, .1, .4), (12, .05, 1)))
    return two(x * sway(r, s, .5, .05)) * .5 + layers(r, s, ((100, 600, .04, 2, .1),))


def make(name, seconds=None):
    """A sound as stereo samples, always the same for the same name."""
    r = np.random.default_rng(zlib.crc32(name.encode()))
    if name in HITS:
        return HITS[name](r)
    long_ = min(max(seconds or 6, .5), 12)                                  # longer beds go round, one end laid over the other
    x = BEDS[name](r, long_ + (1 if (seconds or 6) > 12 else 0))
    if (seconds or 6) <= 12:
        return x
    k = SR
    up = np.sqrt(np.linspace(0, 1, k))[:, None]
    loop = x[:-k].copy()
    loop[:k] = loop[:k] * up + x[-k:] * up[::-1]
    return np.tile(loop, (int(seconds / long_) + 1, 1))[:round(seconds * SR)]


# ---------------------------------------------------------------- the mix

def load(file, mono=False):
    run = subprocess.run([blender.ffmpeg(), "-v", "error", "-i", str(file), "-map", "0:a:0", "-ar", str(SR), "-ac", "1" if mono else "2", "-f", "f32le", "-"], stdin=subprocess.DEVNULL, capture_output=True)
    x = np.frombuffer(run.stdout, "<f4").astype(np.float32)
    if run.returncode or not len(x):
        sys.exit(f"{file} could not be read as sound.")
    return x if mono else x.reshape(-1, 2)


def level(x):
    """dB of the loud parts of a sound: what a listener takes for its loudness."""
    m = (x ** 2).mean(1) if x.ndim == 2 else x ** 2
    n = round(.05 * SR)
    m = m[:len(m) // n * n].reshape(-1, n).mean(1) if len(m) >= n else np.array([m.mean()])
    return 10 * np.log10(np.sort(m)[int(len(m) * .85):].mean() + 1e-12)


def write(file, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(file), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def second(entry, lines):
    """Film second of an entry of sounds.json: "at", "from", or a line and a word."""
    if "line" in entry:
        line = next((x for x in lines if x["i"] == entry["line"]), None)
        if line is None:
            raise ValueError(f"there is no line {entry['line']}")
        at, word = line["start"], entry.get("word")
        if word:
            def bare(w):
                return "".join(c for c in w if c.isalnum() or ord(c) > 0x2ff).casefold()
            at = next((w["start"] for w in line.get("words", ()) if bare(w["word"]) == bare(word)), None)
            if at is None:
                k = line["text"].find(word)
                if k < 0:
                    raise ValueError(f"the word '{word}' is not in line {entry['line']}")
                at = line["start"] + k / len(line["text"]) * (line["end"] - line["start"])
    else:
        at = entry.get("at", entry.get("from"))
        if at is None:
            raise ValueError("it needs a line (and a word), or \"at\", or \"from\" and \"to\"")
    return at + entry.get("shift", 0)


def mix(film, out):
    timing = json.loads((film / "timing.json").read_text(encoding="utf-8"))
    plan = json.loads((film / "sounds.json").read_text(encoding="utf-8")) if (film / "sounds.json").exists() else {}
    voice = load(film / "voice.wav", mono=True)
    n = round(timing["seconds"] * SR)
    voice = np.pad(voice[:n], (0, max(0, n - len(voice))))
    loud = level(voice)
    total = two(voice)

    def fit(x, gain):
        return x * 10 ** ((loud - level(x) + gain) / 20)

    def fades(x, a, b):
        a, b = min(round(a * SR), len(x) // 2), min(round(b * SR), len(x) // 2)
        x = x.copy()
        x[:a] *= np.linspace(0, 1, a)[:, None]
        x[len(x) - b:] *= np.linspace(1, 0, b)[:, None]
        return x
    rows = []
    for k, e in enumerate(plan.get("effects", ()), 1):
        name = e.get("sound", "")
        try:
            at = second(e, timing["lines"])
            file = film / name
            if name not in HITS and name not in BEDS and not (name and file.is_file()):
                raise ValueError(f"'{name}' is neither a file in the film folder nor one of: {', '.join([*HITS, *BEDS])}")
        except ValueError as error:
            sys.exit(f"sounds.json, effect {k}: {error}")
        long_ = e.get("for") or (e["to"] - at if "to" in e else None)
        if name in BEDS:
            long_ = long_ or 3.
        x = make(name, long_) if name in HITS or name in BEDS else load(file)
        if long_:
            x = fades(x[:round(long_ * SR)], .25 if name in BEDS else .01, .4 if name in BEDS else .1)
        x = fit(x, e.get("gain", -18 if name in BEDS else -5))
        i = round(at * SR)
        x, i = (x[-i:], 0) if i < 0 else (x, i)
        x = x[:max(0, n - i)]
        total[i:i + len(x)] += x
        rows.append((at, name, len(x) / SR))
    music = plan.get("music")
    if music:
        if not (film / music.get("file", "")).is_file():
            sys.exit(f"sounds.json: the music '{music.get('file')}' is not in the film folder.")
        x = load(film / music["file"])
        a, b = music.get("from", 0), min(music.get("to", timing["seconds"]), timing["seconds"])
        many = round((b - a) * SR)
        x = fades(np.tile(x, (many // len(x) + 1, 1))[:many], .3, 1.2)
        # it steps back where the voice is known to speak: 0.15 s before a line, and up again only in a gap worth hearing
        t = (np.arange(many) / SR + a)[::480]
        speaks = np.zeros(len(t))
        for p in timing["lines"]:
            speaks[(t > p["start"] - .15) & (t < p["end"] + .35)] = 1
        width = 25
        soft = np.convolve(np.pad(speaks, width, mode="edge"), np.ones(2 * width + 1) / (2 * width + 1), "valid")
        gain = 10 ** (music.get("under_voice", -8) * np.repeat(soft, 480)[:many] / 20)
        i = round(a * SR)
        total[i:i + many] += (fit(x, music.get("gain", -10)) * np.pad(gain, (0, many - len(gain)), mode="edge")[:, None]).astype(np.float32)[:n - i]
    peak = np.abs(total).max()
    write(out, total / max(peak / .7, 1e-6))                                # film.py sets the loudness afterwards
    for at, name, long_ in sorted(rows):
        print(f"{at:7.2f} s  {name} ({long_:.1f} s)")
    if music:
        print(f"music {music['file']}")


def main():
    args = blender.arguments()
    ap = argparse.ArgumentParser(prog="sounds.py", formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("list")
    m = sub.add_parser("make")
    m.add_argument("names", nargs="+")
    m.add_argument("--seconds", type=float, default=6)
    m.add_argument("--out", type=Path, default=Path("sounds"))
    x = sub.add_parser("mix")
    x.add_argument("film", type=Path)
    x.add_argument("out", type=Path)
    a = ap.parse_args(args)
    if a.do == "list":
        for title, group in (("one-off", HITS), ("as long as you want", BEDS)):
            print(title + "\n" + "\n".join(f"  {k:8s} {f.__doc__}" for k, f in group.items()))
        return
    if np is None:
        blender.inside(Path(__file__).resolve(), args)
        return
    if a.do == "mix":
        return mix(a.film, a.out)
    a.out.mkdir(parents=True, exist_ok=True)
    for name in [*HITS, *BEDS] if a.names == ["all"] else a.names:
        if name not in HITS and name not in BEDS:
            sys.exit(f"There is no sound '{name}'. See: python sounds.py list")
        s = make(name, a.seconds)
        write(a.out / f"{name}.wav", s / np.abs(s).max() * .7)
        print(a.out / f"{name}.wav")


if __name__ == "__main__":
    main()
