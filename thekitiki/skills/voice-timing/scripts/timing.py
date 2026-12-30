# SPDX-License-Identifier: GPL-3.0-or-later
"""script.txt and a recording -> voice.wav and timing.json: when every line and word is spoken. No speech model, nothing to install but ffmpeg.

  python timing.py films/x                        do it: takes voice/01.*, voice/02.* ... (one file per line of the script),
                                                  else the only file in voice/, else voice.wav
  python timing.py films/x --line 4 12.30 14.10   correct line 4 by hand: start, end
  python timing.py films/x --word 4 crack 12.95   correct one word of line 4 (the second "crack" is crack#2)
  python timing.py films/x --check                only look at voice.wav and timing.json again

--gap .28     silence between two lines that come from two files; a line that ends in a comma gets less
--shorten .5  cut pauses longer than this down to it (one recording only)
--level       bring the lines of separate files to the same loudness
--force       replace a timing.json that holds corrections made by hand
"""
import argparse
import array
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import wave
from operator import mul
from pathlib import Path

RATE, HOP = 48000, .01          # samples a second of voice.wav; seconds per loudness step
SOUND = {".wav", ".m4a", ".mp3", ".aac", ".ogg", ".oga", ".opus", ".flac", ".amr", ".3gp", ".3ga", ".mp4", ".mov", ".webm", ".caf", ".aif", ".aiff", ".wma"}


# ---------------------------------------------------------------- how long a word takes to say, in any script

LONG = re.compile(r"\b(AA|II|UU|EE|OO|AI|AU|AAI|VOCALIC RR)$")
NO_SPACES = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]")            # Chinese and Japanese: every sign can end a word
LATIN_VOWELS = set("aeiouyæøœıаеёиоуыэюяєіїαεηιουω")


def weight(word):
    """Relative spoken length. The Indic numbers were fitted on 36 Telugu takes (577 lines); the others are set by hand and
    checked on made voices (SKILL.md has the errors)."""
    cons = short = long_ = marks = 0
    open_ = False                                       # an Indic consonant that still carries its own "a"
    vowel = None                                        # the vowel group of an alphabet
    letters = 0
    whole = unicodedata.normalize("NFC", word)
    for ch in whole:
        kind, name = unicodedata.category(ch), unicodedata.name(ch, "")
        if kind in ("Nd", "No"):
            short, cons, open_ = short + 3 + open_, cons + 3, False
        elif "VIRAMA" in name:
            open_ = False
        elif "VOWEL SIGN" in name:
            open_ = False
            if LONG.search(name):
                long_ += 1
            else:
                short += 1
        elif re.search(r"ANUSVARA|VISARGA|CANDRABINDU|TIPPI|ADDAK", name):
            marks += 1
        elif re.match(r"CJK|KANGXI", name):
            letters, long_, cons = letters + 1, long_ + 1, cons + 1
        elif name.startswith("HANGUL SYLLABLE"):
            cons, short = cons + 1.4, short + 1
        elif re.match(r"(HIRAGANA|KATAKANA)", name):
            cons, short, letters = cons + (0 if "SMALL" in name else .8), short + (0 if "SMALL" in name else 1), letters + 1
        elif kind == "Lm" and name.endswith("PROLONGED SOUND MARK"):
            short += 1
        elif re.match(r"(DEVANAGARI|BENGALI|GURMUKHI|GUJARATI|ORIYA|TAMIL|TELUGU|KANNADA|MALAYALAM|SINHALA) LETTER", name):
            short += open_
            tail = name.split("LETTER ")[1]
            open_ = not re.match(r"(SHORT |CANDRA |VOCALIC |ARCHAIC )?[AEIOU]+$|VOCALIC", tail)
            if open_:
                cons += 1
            elif LONG.search(name):
                long_ += 1
            else:
                short += 1
        elif re.match(r"(ARABIC|HEBREW|SYRIAC) LETTER", name):       # short vowels are spoken, but not written
            if re.search(r"LETTER (ALEF|WAW|YEH|VAV|YOD)", name):
                long_ += .6
            else:
                cons, short = cons + 1, short + .6
        elif kind[0] == "L":
            plain = unicodedata.normalize("NFD", ch.lower())[0]
            is_vowel = plain in LATIN_VOWELS
            if is_vowel and not vowel:
                short += 1.6
            elif is_vowel:
                short += .35
            else:
                cons += .8
            vowel = is_vowel
    if vowel and letters == 0 and re.search(r"[^aeiouy]e$", whole.lower().rstrip(".,;:!?\"'”’)")) and short > 2:
        short -= 1.2                                    # a silent e at the end, most of the time
    if whole.isascii() and len(whole) > 1 and whole.strip(".,;:!?").isupper():
        short += 1.2 * sum(c.isalpha() for c in whole)  # ISRO, GPS: often read letter by letter
    total = cons + 1.24 * (short + open_) + 2.2 * long_ + .8 * marks
    return total + (.3 if letters else 2.4) if total else 0.


def split(line):
    """The words of a line. Chinese and Japanese have no spaces, so there every sign stands alone, with its punctuation."""
    out = []
    for piece in line.split():
        if not NO_SPACES.search(piece):
            out.append(piece)
            continue
        for ch in piece:
            alone = NO_SPACES.match(ch) and ch != "ー"
            joins = out and not weight(ch) or out and not alone and out[-1][-1:].isalnum() and not NO_SPACES.match(out[-1][-1])
            if joins and out or ch == "ー" and out:
                out[-1] += ch
            else:
                out.append(ch)
    words = []
    for w in out:                                       # a dash or a quote alone belongs to the word before it
        if weight(w) or not words:
            words.append(w)
        else:
            words[-1] += " " + w
    return words


# ---------------------------------------------------------------- sound

def ffmpeg():
    found = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not found:
        sys.exit("ffmpeg was not found. Install it (https://ffmpeg.org/download.html) or set FFMPEG to its full path.")
    return found


def load(file):
    """Any sound file as 16-bit mono samples."""
    run = subprocess.run([ffmpeg(), "-v", "error", "-i", str(file), "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                         stdin=subprocess.DEVNULL, capture_output=True)
    if run.returncode or len(run.stdout) < RATE // 10:
        said = run.stderr.decode("utf-8", "replace").strip().splitlines()
        sys.exit(f"{file} could not be read as sound. {said[-1] if said else 'It is empty.'}")
    out = array.array("h", run.stdout)
    if sys.byteorder == "big":
        out.byteswap()
    return out


def save(file, samples):
    part = file.with_name("part-" + file.name)
    if sys.byteorder == "big":
        samples = array.array("h", samples)
        samples.byteswap()
    with wave.open(str(part), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.tobytes())
    part.replace(file)


def loudness(samples):
    """dB per step, 0 dB = full scale."""
    n, out = int(RATE * HOP), []
    for i in range(0, len(samples) - n + 1, n):
        frame = samples[i:i + n]
        out.append(10 * math.log10(sum(map(mul, frame, frame)) / n / 32768 ** 2 + 1e-10))
    return out


def threshold(db):
    """(speech level, noise level, border between the two)."""
    row = sorted(db)
    level, floor = row[int(len(row) * .9)], row[int(len(row) * .04)]
    return level, floor, min(max(level - 32, floor + 7), level - 9)


def pauses(db, shortest=.05):
    """Quiet stretches inside the speech, and where speech starts and ends, in seconds."""
    level, _, border = threshold(db)
    quiet = [d < border for d in db]
    i = 0
    while i < len(db):                                  # a breath or a click is a weak sound with quiet around it
        j = i
        while j < len(db) and not quiet[j]:
            j += 1
        weak = level - (20 if 4 < j - i < 12 else 12)
        if j > i and max(db[i:j]) < weak:
            quiet[i:j] = [True] * (j - i)
        i = j + 1
    if False not in quiet:
        sys.exit("There is no speech in this recording.")
    first, last = quiet.index(False), len(quiet) - quiet[::-1].index(False)
    found, i = [], first
    while i < last:
        if quiet[i]:
            j = i
            while quiet[j]:
                j += 1
            if (j - i) * HOP >= shortest - 1e-9:
                found.append((i * HOP, j * HOP))
            i = j
        else:
            i += 1
    return found, first * HOP, last * HOP


# ---------------------------------------------------------------- which pause is which gap between two words

# For each kind of gap: the share that carries a pause, mean and spread of log(pause seconds). Measured on 36 Telugu takes.
GAPS = {"line": (.97, -1.05, .60), "stop": (.94, -1.35, .58), "comma": (.80, -1.74, .62), "plain": (.11, -2.50, .50)}
INSIDE = (.06, -2.60, .50)      # the short closure in the middle of a word
SPREAD = .17                    # error of the expected length of a stretch of speech, in seconds per root second
REACH = 6                       # so many pauses in a row may be closures


def bell(length, mean, spread):
    z = (math.log(length) - mean) / spread
    return -.5 * z * z - math.log(spread)


def kind(word):
    tail = word.rstrip("\"'”’»」』)）").rstrip()[-1:]
    return "stop" if tail in tuple(".!?…।॥。！？؟۔") else "comma" if tail in tuple(",;:–—-،؛、，；：") else "plain"


def logsum(values):
    top = max(values)
    return top + math.log(sum(math.exp(v - top) for v in values))


def match(lines, quiet, first, last):
    """Best place of every line and word: forward and backward over all pairs (pause, gap between two words). A pair scores by
    how well the speech between two pauses fits the words between them, and how usual such a pause is at such a gap.
    Returns (rows, how likely the whole reading is, misfit)."""
    parts = [split(line) for line in lines]
    words = [w for p in parts for w in p]
    line_end, total = set(), 0
    for p in parts:
        total += len(p)
        line_end.add(total)
    gaps = [None] + [GAPS["line" if g in line_end else kind(words[g - 1])] for g in range(1, total + 1)]
    size, silent = [0.], [0., 0.]
    for w in words:
        size.append(size[-1] + weight(w))
    for g in range(1, total):
        silent.append(silent[-1] + math.log(1 - gaps[g][0]))           # silent[g + 1] covers the gaps 1..g
    spots = [(first, first)] + quiet + [(last, last)]
    end = len(spots) - 1
    spoken, inside = [0.], [0., 0.]
    for a, b in zip(spots, spots[1:]):
        spoken.append(spoken[-1] + b[0] - a[1])                        # speech before each spot
    for a, b in quiet:
        inside.append(inside[-1] + math.log(INSIDE[0]) + bell(b - a, *INSIDE[1:]))
    pace = spoken[-1] / size[-1]
    slack = 1.5 + .06 * spoken[-1]
    options = [[0]] + [[g for g in range(1, total) if abs(size[g] * pace - spoken[i]) <= slack] for i in range(1, end)] + [[total]]

    ahead, best, back, into = {(0, 0): 0.}, {(0, 0): 0.}, {}, {}
    for i in range(1, end + 1):
        for g in options[i]:
            own = 0.
            if i < end:
                p, m, s = gaps[g]
                own = math.log(p) + bell(spots[i][1] - spots[i][0], m, s)
            links = []
            for h in range(max(0, i - 1 - REACH), i):
                skipped = inside[i] - inside[h + 1] if i > h + 1 else 0.
                said = spoken[i] - spoken[h]
                for f in options[h]:
                    if f >= g or (h, f) not in ahead:
                        continue
                    want = (size[g] - size[f]) * pace
                    var = SPREAD ** 2 * max(want, .15) + .0004
                    off = min((said - want) ** 2 / var, 60)            # a missing line must cost much, not make it impossible
                    links.append(((h, f), own + skipped + silent[g] - silent[f + 1] - .5 * off - .5 * math.log(var)))
            if links:
                into[i, g] = links
                ahead[i, g] = logsum([ahead[p] + s for p, s in links])
                back[i, g], best[i, g] = max(((p, best[p] + s) for p, s in links), key=lambda x: x[1])
    finish = (end, total)
    if finish not in ahead:
        return None, -1e9, 99.
    behind = {finish: 0.}
    for node in sorted(into, reverse=True):
        if node in behind:
            for p, s in into[node]:
                v = behind[node] + s
                behind[p] = logsum([behind[p], v]) if p in behind else v
    path = [finish]
    while path[-1] != (0, 0):
        path.append(back[path[-1]])
    path.reverse()

    # start and end of every word: exact at a pause, shared out by length between two pauses
    begins, ends, sure = [0.] * total, [0.] * total, [0.] * total
    offs = []
    for (h, f), (i, g) in zip(path, path[1:]):
        said, long_ = spoken[i] - spoken[h], size[g] - size[f]
        offs.append((said - long_ * pace) / math.sqrt(SPREAD ** 2 * max(long_ * pace, .15)))
        here = math.exp(min(0., ahead[h, f] + behind[h, f] - ahead[finish]))
        for k in range(f, g):
            want = spoken[h] + said * (size[k] - size[f]) / long_
            s = h if k == f else max(n for n in range(h, i) if spoken[n] <= want + 1e-9)
            begins[k] = spots[s][1] + want - spoken[s]
            sure[k] = here if k == f else here * (.7 if re.search(r"[\u0590-\u08ff]", words[k]) else .85)      # measured shares, see SKILL.md
            if k > f:
                ends[k - 1] = begins[k]
        ends[g - 1] = spots[i][0]
    rows, k = [], 0
    for n, (line, p) in enumerate(zip(lines, parts), 1):
        here = [{"word": w, "start": round(begins[k + j], 3), "end": round(ends[k + j], 3), "sure": round(sure[k + j], 2)} for j, w in enumerate(p)]
        k += len(p)
        rows.append({"i": n, "text": line, "start": round(begins[k - len(p)], 3), "end": round(ends[k - 1], 3), "sure": round(sure[k - len(p)], 2), "words": here})
    for a, b in zip(rows, rows[1:]):
        a["sure"] = round(min(a["sure"], b["sure"]), 2)                # a line is as sure as both its ends
    return rows, ahead[finish], math.sqrt(sum(o * o for o in offs) / len(offs))


def one_line(text, samples, start):
    """Words of a line whose own sound is known: the same reading inside it."""
    quiet, first, last = pauses(loudness(samples))
    rows, _, misfit = match([text], [q for q in quiet if q[0] > first and q[1] < last], first, last)
    row = rows[0]
    row.update(start=round(start + first, 3), end=round(start + last, 3), sure=1.)
    for w in row["words"]:
        w.update(start=round(start + w["start"], 3), end=round(start + w["end"], 3))
    return row, misfit


# ---------------------------------------------------------------- the two ways in

def fade(samples, seconds=.008):
    n = min(int(seconds * RATE), len(samples) // 2)
    for k in range(n):
        samples[k] = int(samples[k] * k / n)
        samples[-1 - k] = int(samples[-1 - k] * k / n)
    return samples


def join(files, lines, gap, same_level):
    """One file per line: trim each, put them in a row. The times of the lines are then known, not found."""
    out, rows, takes = array.array("h", bytes(2 * int(.05 * RATE))), [], []
    for file in files:
        raw = load(file)
        db = loudness(raw)
        _, first, last = pauses(db)
        level = threshold(db)[0]
        a, b = max(0., first - .06), min(len(raw) / RATE, last + .12)
        takes.append((fade(raw[int(a * RATE):int(b * RATE)]), level, first - a, b - last))
    middle = sorted(t[1] for t in takes)[len(takes) // 2]
    for n, (text, (take, level, _, tail)) in enumerate(zip(lines, takes), 1):
        if same_level:
            gain = min(10 ** ((middle - level) / 20), 32000 / max(1, max(map(abs, take))))
            take = array.array("h", (int(s * gain) for s in take))
        row, _ = one_line(text, take, len(out) / RATE)
        rows.append(dict(row, i=n))
        out.extend(take)
        if n < len(lines):
            rest = max(0., gap * (.6 if kind(text) == "comma" else 1) - tail - takes[n][2])        # some quiet is already in the two takes
            out.extend(array.array("h", bytes(2 * int(rest * RATE))))
    out.extend(array.array("h", bytes(2 * int(.25 * RATE))))
    return out, rows


def tidy(samples, longest):
    """Cut the quiet before and after the speech, and pauses down to `longest`. Only the quietest stretch of a pause goes."""
    db = loudness(samples)
    quiet, first, last = pauses(db)
    keep, at = [], max(0., first - .05)
    for a, b in quiet:
        n = round((b - a - longest) / HOP) if longest else 0
        lo, hi = round((a + .1) / HOP), round((b - .1) / HOP) - n
        if n > 0 and hi >= lo:
            spot = min(range(lo, hi + 1), key=lambda i: max(db[i:i + n]))
            keep.append((at, spot * HOP))
            at = (spot + n) * HOP
    keep.append((at, min(len(samples) / RATE, last + .3)))
    out = array.array("h")
    for a, b in keep:
        out.extend(fade(samples[int(a * RATE):int(b * RATE)]))
    return out


# ---------------------------------------------------------------- what may be wrong

def sound_problems(samples):
    out, run, clipped = [], 0, []
    if max(map(abs, samples)) >= 32700:
        for i, s in enumerate(samples):
            run = run + 1 if abs(s) >= 32700 else 0
            if run == 4 and (not clipped or i / RATE - clipped[-1] > .5):
                clipped.append(i / RATE)
    if len(clipped) > 2:
        out.append(f"clipped (too loud) at {len(clipped)} places, first at {clipped[0]:.1f} s: record again, farther away or lower")
    db = loudness(samples)
    level, floor, _ = threshold([d for d in db if d > -95] or db)
    if level - floor < 30:
        out.append(f"noisy: the quiet parts are only {level - floor:.0f} dB below the voice (a quiet room gives 40 and more). The times get worse too")
    if level < -38:
        out.append(f"very quiet ({level:.0f} dB): record nearer to the phone")
    return out


def line_problems(rows, quiet=()):
    out = [f"{b - a:.1f} s of silence at {a:.1f} s" for a, b in quiet if b - a > .9]
    pace = sorted((r["end"] - r["start"]) / sum(map(weight, split(r["text"]))) for r in rows)[len(rows) // 2]
    for r in rows:
        want = pace * sum(map(weight, split(r["text"])))
        ratio = (r["end"] - r["start"]) / want
        if len(rows) > 2 and (ratio < .6 or ratio > 1.65) and abs(r["end"] - r["start"] - want) > .5:
            out.append(f"line {r['i']} lasts {r['end'] - r['start']:.1f} s, but its text needs about {want:.1f} s: a word missing, said twice, or a wrong place")
    return out


def lost_line(lines, quiet, first, last, score):
    """Would the reading fit much better without one line, or with one line said twice?"""
    if len(lines) < 3:
        return []
    tries = []
    for n in range(len(lines)):
        for what, other in (("seems not to be in the recording", lines[:n] + lines[n + 1:]), ("seems to be said twice", lines[:n + 1] + lines[n:])):
            tries.append((match(other, quiet, first, last)[1], f"line {n + 1} {what}"))
    top, text = max(tries)
    return [text + ": listen there"] if top > score + 9 else []


# ---------------------------------------------------------------- corrections by hand

def write(film, data):
    part = film / "part-timing.json"
    part.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    part.replace(film / "timing.json")


def spread(row, fixed):
    """Words between fixed ones are shared out again by length. fixed: {place of the word: second}."""
    words = row["words"]
    marks = [(0, row["start"]), *sorted((k, t) for k, t in fixed.items() if k), (len(words), row["end"])]
    for (a, t), (b, u) in zip(marks, marks[1:]):
        size = [weight(w["word"]) or .1 for w in words[a:b]]
        for k in range(a, b):
            words[k]["start"] = round(t + (u - t) * sum(size[:k - a]) / sum(size), 3)
            words[k]["end"] = round(t + (u - t) * sum(size[:k - a + 1]) / sum(size), 3)


def by_hand(film, line, word):
    file = film / "timing.json"
    if not file.exists():
        sys.exit(f"{file} is not there yet: run timing.py {film} first.")
    data = json.loads(file.read_text(encoding="utf-8"))
    rows = {r["i"]: r for r in data["lines"]}
    n = int((line or word)[0])
    if n not in rows:
        sys.exit(f"There is no line {n}; the script has {len(rows)}.")
    row = rows[n]
    row.setdefault("words", [{"word": w, "start": 0.} for w in split(row["text"])])
    fixed = {k: w["start"] for k, w in enumerate(row["words"]) if w.get("by_hand")}
    if line:
        start, end = float(line[1]), float(line[2])
        if not 0 <= start < end <= data["seconds"] + 1e-6:
            sys.exit(f"Start and end must lie in the film (0 to {data['seconds']} s), start first.")
        old, was = row["start"], row["end"] - row["start"]
        row.update(start=start, end=end, sure=1., by_hand=True)
        if fixed or was <= 0:
            spread(row, {k: t for k, t in fixed.items() if start < t < end})
        else:                                           # keep the pauses found inside the line
            for w in row["words"]:
                for side in ("start", "end"):
                    w[side] = round(start + (w.get(side, w["start"]) - old) * (end - start) / was, 3)
        for other, side in ((rows.get(n - 1), "end"), (rows.get(n + 1), "start")):
            if other and (other["end"] > start if side == "end" else other["start"] < end):
                other[side] = start if side == "end" else end
                if other["end"] - other["start"] < .1:
                    sys.exit(f"That leaves no room for line {other['i']}. Correct that line first.")
                spread(other, {k: w["start"] for k, w in enumerate(other["words"]) if other["start"] < w["start"] < other["end"] and w.get("by_hand")})
                print(f"line {other['i']} now {other['start']:.2f} to {other['end']:.2f}")
    else:
        name, _, nth = word[1].partition("#")

        def bare(w):
            return "".join(c for c in w if unicodedata.category(c)[0] in "LMN").casefold()
        places = [k for k, w in enumerate(row["words"]) if bare(w["word"]) == bare(name)]
        if len(places) < int(nth or 1):
            sys.exit(f"'{word[1]}' is not in line {n}: {' | '.join(w['word'] for w in row['words'])}")
        k, t = places[int(nth or 1) - 1], float(word[2])
        if not row["start"] <= t < row["end"]:
            sys.exit(f"{t} s is outside line {n} ({row['start']} to {row['end']} s). Correct the line first with --line.")
        row["words"][k].update(sure=1., by_hand=True)
        fixed[k] = t
        if k == 0:
            row["start"] = t
        kept = {j: w["start"] for j, w in enumerate(row["words"]) if w.get("sure", 0) > .9 and j != k and (w["start"] - t) * (j - k) > 0}
        spread(row, {**kept, **fixed})
    write(film, data)
    print(f"line {n}: {row['start']:.2f} to {row['end']:.2f}  " + "  ".join(f"{w['word']} {w['start']:.2f}" for w in row["words"]))


# ---------------------------------------------------------------- the whole thing

def main():
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("film", type=Path)
    ap.add_argument("--line", nargs=3, metavar=("N", "START", "END"), help=argparse.SUPPRESS)
    ap.add_argument("--word", nargs=3, metavar=("N", "WORD", "START"), help=argparse.SUPPRESS)
    ap.add_argument("--check", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--gap", type=float, default=.28, help=argparse.SUPPRESS)
    ap.add_argument("--shorten", type=float, help=argparse.SUPPRESS)
    ap.add_argument("--level", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--force", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    film = a.film
    if a.line or a.word:
        try:
            return by_hand(film, a.line, a.word)
        except ValueError:
            ap.error("numbers are wanted here: --line 4 12.30 14.10 or --word 4 crack 12.95")
    script, wav, out = film / "script.txt", film / "voice.wav", film / "timing.json"
    if not script.exists():
        sys.exit(f"{script} is missing: one spoken sentence per line.")
    lines = [x.strip() for x in script.read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    for n, x in enumerate(lines, 1):
        if not any(map(weight, x.split())):
            sys.exit(f"Line {n} of script.txt has nothing to say: {x}")
    if not lines:
        sys.exit(f"{script} is empty.")

    found, notes = [], []
    if a.check:
        if not (wav.exists() and out.exists()):
            sys.exit("--check needs voice.wav and timing.json.")
        samples, rows = load(wav), json.loads(out.read_text(encoding="utf-8"))["lines"]
        if [r["text"] for r in rows] != lines:
            found.append("script.txt was changed after the timing was made: record the changed lines again and run timing.py")
        found += line_problems(rows, pauses(loudness(samples))[0])
    else:
        if out.exists() and '"by_hand"' in out.read_text(encoding="utf-8") and not a.force:
            sys.exit(f"{out} holds corrections made by hand. Add --force to make it new and lose them.")
        folder = film / "voice"
        takes = sorted(f for f in folder.iterdir() if f.suffix.lower() in SOUND and not f.name.startswith(".")) if folder.is_dir() else []
        single = {}
        for f in takes:
            number = re.match(r"\d+", f.stem)
            if number:
                single.setdefault(int(number[0]), []).append(f)
        if single and not (len(takes) == 1 and len(lines) > 1):
            twice = [f"{x[0].name} and {x[1].name}" for x in single.values() if len(x) > 1]
            missing = [n for n in range(1, len(lines) + 1) if n not in single]
            extra = [x[0].name for n, x in single.items() if not 1 <= n <= len(lines)]
            if twice or missing or extra:
                sys.exit("The files in voice/ do not fit the script" + (f"; no file for line {', '.join(map(str, missing))}" if missing else "")
                         + (f"; two files for one line: {twice[0]}" if twice else "") + (f"; no such line: {', '.join(extra)}" if extra else "") + f". The script has {len(lines)} lines.")
            samples, rows = join([single[n][0] for n in range(1, len(lines) + 1)], lines, a.gap, a.level)
            found += line_problems(rows)
            print(f"{len(lines)} files joined: the times of the lines are exact, those of words inside a line are worked out")
        else:
            if len(takes) > 1:
                sys.exit("voice/ holds several files without line numbers. Name them 01, 02 ... like the lines, or leave only one.")
            if not takes and not wav.exists():
                sys.exit(f"No voice found. Put 01.m4a, 02.m4a ... or one recording into {folder}, or make one with speak.py.")
            samples = tidy(load(takes[0] if takes else wav), a.shorten) if takes or a.shorten else load(wav)
            quiet, first, last = pauses(loudness(samples))
            rows, score, misfit = match(lines, quiet, first, last)
            if rows is None:
                sys.exit("The pauses do not fit this script at all: the recording is of another text.")
            found += lost_line(lines, quiet, first, last, score) + line_problems(rows, quiet)
            weak = [str(r["i"]) for r in rows if r["sure"] < .8]
            if weak:
                notes.append(f"not sure of line {', '.join(weak)}: listen at those seconds, correct with --line")
            if misfit > 1.8 or score / len(lines) < -6:                       # good takes: misfit 0.5 to 1.1, score a line 1 to 4
                found.append("pauses and words fit badly: is this really the recording of this script, whole and in this order?")
        brief = film / "brief.json"
        fps = json.loads(brief.read_text(encoding="utf-8-sig")).get("fps", 24) if brief.exists() else 24
        whole = round(math.ceil(len(samples) / RATE * fps - .01) / fps * RATE)               # the film ends on a whole picture
        rough = len(samples) != whole
        samples = samples[:whole] + array.array("h", bytes(2 * max(0, whole - len(samples))))
        if rough or takes or a.shorten or not wav.exists():
            save(wav, samples)
        write(film, {"seconds": round(len(samples) / RATE, 4), "lines": rows})
    found = sound_problems(samples) + found
    for r in rows:
        print(f"{r['i']:3d}  {r['start']:6.2f} {r['end']:6.2f}  sure {r.get('sure', 1):.2f}  {r['text'][:70]}")
    print(f"{len(samples) / RATE:.2f} s of voice")
    for x in found + notes:
        print("LOOK:", x)
    return bool(found)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")     # a Windows console may not know the letters
    sys.exit(main())
