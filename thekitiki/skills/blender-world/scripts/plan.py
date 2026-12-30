# SPDX-License-Identifier: GPL-3.0-or-later
"""Read a shot list and say what is wrong with it. Plain Python:  python plan.py shots.json     (format: references/shot-plan.md)"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kit.voice import word_second  # noqa: E402


def read(file):
    """(shot list, voice lines) of a shots.json; the lines come from the timing.json it names, or [] without a voice."""
    file = Path(file).resolve()
    plan = json.loads(file.read_text(encoding="utf-8"))
    timing = file.parent / plan.get("timing", "timing.json")
    return plan, json.loads(timing.read_text(encoding="utf-8"))["lines"] if timing.exists() else []


def second(line, word, occurrence=None):
    """Film second of a word in a voice line, or None if that occurrence is missing."""
    return word_second(line, word, occurrence, selector='"occurrence": 2')


def problems(plan, lines, folder):
    """Everything that would hurt the film, one sentence each."""
    out, spoken, seen, fps = [], {x["i"]: x for x in lines}, set(), plan.get("fps", 24)
    shots = plan.get("shots") or []
    if not shots:
        return ["there are no shots"]
    if abs(shots[0]["start"]) > 1e-6:
        out.append("the first shot does not start at 0")
    for a, b in zip(shots, shots[1:]):
        if abs(a["end"] - b["start"]) > .5 / fps:
            out.append(f"{b['id']} starts at {b['start']} s, but {a['id']} ends at {a['end']} s")
    for s in shots:
        i, length = s["id"], s["end"] - s["start"]
        if i in seen:
            out.append(f"{i}: this id is there twice")
        seen.add(i)
        out += [f"{i}: '{key}' is empty" for key in ("shows", "camera", "waits_for") if not str(s.get(key) or "").strip()]
        out += [f"{i}: {key} {s[key]} s is no whole frame" for key in ("start", "end") if abs(s[key] * fps - round(s[key] * fps)) > .01]
        if length < 1:
            out.append(f"{i}: lasts only {length:.2f} s")
        if s.get("clip"):
            if not (folder / s["clip"]).exists():
                out.append(f"{i}: the clip {s['clip']} is missing")
        elif not (folder / s.get("scene", plan.get("scene", "world.py"))).exists():
            out.append(f"{i}: its scene file is missing")
        at = []
        for e in s.get("events", []):
            t = e.get("at")
            occurrence = e.get("occurrence")
            if t is None and e.get("line") in spoken:
                try:
                    t = second(spoken[e["line"]], e.get("word"), occurrence)
                except ValueError as error:
                    out.append(f"{i}: {error}")
                    continue
            if t is None:
                if occurrence is None:
                    out.append(f"{i}: the word '{e.get('word')}' is not in line {e.get('line')}")
                else:
                    out.append(f"{i}: line {e.get('line')} has no occurrence {occurrence} of {e.get('word')!r}")
            elif not s["start"] - .1 <= t < s["end"]:
                out.append(f"{i}: '{e['what'][:40]}' falls at {t:.1f} s, outside the shot")
            else:
                at.append(t)
        marks = [s["start"], *sorted(at), s["end"]]
        gap, where = max((b - a, a) for a, b in zip(marks, marks[1:]))
        if gap > 3:
            out.append(f"{i}: nothing happens for {gap:.1f} s from {where:.1f} s")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    plan, lines = read(sys.argv[1])
    found = problems(plan, lines, Path(sys.argv[1]).resolve().parent)
    print("\n".join(found) or f"{len(plan['shots'])} shots, nothing wrong")
    sys.exit(bool(found))
