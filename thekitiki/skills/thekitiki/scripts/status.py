#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Where does this film stand, and what comes next?

  python status.py films/crane                    every step: done, out of date or missing; then the next step
  python status.py films/crane --yes story        the person has said yes to the script (story, stills or rough)
  python status.py films/crane --json             the same for a program

It judges by what the files say: lines, times and lengths that no longer fit each other. Where contents cannot tell, the
later file wins. A yes belongs to what the person saw; when that changes, the question is open again.
Exit code: 0 the film is finished, 1 something is left to do, 2 this is no film folder.
"""
import argparse
import hashlib
import json
import sys
import wave
from pathlib import Path

DONE, OLD, MISSING, ASK, BROKEN = "done", "out of date", "missing", "waits for the person", "broken"
YES = {"story": ("script.txt",), "stills": ("shots.json",), "rough": ("rough.mp4",)}


def stop(text):
    print(text, file=sys.stderr)
    sys.exit(2)


class Film:
    def __init__(self, folder):
        self.dir = Path(folder)
        self.bad = {}
        self.plan = self.json("shots.json") or {}
        scene = self.plan.get("scene", "world.py")
        self.sources = sorted({s.get("clip") or s.get("scene", scene) for s in self.plan.get("shots") or []})

    def has(self, *names):
        return all((self.dir / n).is_file() and (self.dir / n).stat().st_size for n in names)

    def json(self, name):
        """Contents, or None. A file that cannot be read is remembered as broken."""
        if not self.has(name):
            return None
        try:
            found = json.loads((self.dir / name).read_text(encoding="utf-8-sig"))
            if isinstance(found, dict):
                return found
            self.bad[name] = "does not hold what references/files.md describes"
        except ValueError as error:
            self.bad[name] = str(error)
        return None

    def lines(self):
        return [x.strip() for x in (self.dir / "script.txt").read_text(encoding="utf-8-sig").splitlines() if x.strip()]

    def later(self, name, *sources):
        """The first source that was changed after this file. Two seconds of grace: copying can shuffle them."""
        made = (self.dir / name).stat().st_mtime
        return next((s for s in sources if self.has(s) and (self.dir / s).stat().st_mtime > made + 2), None)

    def ready(self, what):
        if what != "stills":
            return self.has(*YES[what])
        return bool(self.sources) and all(self.has(n) or (
            (self.dir / n).is_dir() and any((self.dir / n).iterdir())) for n in self.sources)

    def mark(self, what):
        h = hashlib.sha256()
        for name in (["shots.json", *self.sources] if what == "stills" else YES[what]):
            path = self.dir / name
            if what == "stills" and name != "shots.json" and path.suffix.lower() != ".py":
                for f in sorted(path.iterdir()) if path.is_dir() else [path]:
                    h.update(f"{f.name}:{f.stat().st_size}:{f.stat().st_mtime_ns}".encode())
                continue
            data = (self.dir / name).read_bytes() if self.has(name) else b""
            h.update(data.replace(b"\r\n", b"\n") if name != "rough.mp4" else data)
        return h.hexdigest()[:16]


def steps(film):
    """[(step, state, why, what to do next)] in the order of work."""
    out = []

    def add(step, state, why, todo):
        out.append(dict(step=step, state=state, why=why, next=todo))

    def yes(what, needs, show):
        if not needs:
            add(f"yes to the {what}", MISSING, "comes later", show)
        elif film.brief_yes.get(what) == film.mark(what) or (what == "stills" and film.brief_yes.get(what) and film.has("rough.mp4")):
            # once there is a rough film, repairs change the world all the time; the question is then asked of the film
            add(f"yes to the {what}", DONE, "", "")
        else:
            add(f"yes to the {what}", ASK, "changed since the last yes" if film.brief_yes.get(what) else "", f"{show} After a yes, rerun this command with --yes {what}.")

    brief = film.json("brief.json")
    film.brief_yes = (brief or {}).get("yes") or {}
    lacks = [k for k in ("topic", "language", "seconds", "voice") if not (brief or {}).get(k)]
    if brief and not lacks:
        add("brief", DONE, "", "")
    else:
        add("brief", BROKEN if "brief.json" in film.bad else MISSING, film.bad.get("brief.json") or ("it lacks " + ", ".join(lacks) if brief else ""), "Write brief.json (skill thekitiki).")

    # story
    facts, script = film.json("facts.json"), film.lines() if film.has("script.txt") else []
    claims = facts.get("claims", []) if facts else []
    wrong = [str(c.get("line")) for c in claims if c.get("verdict") != "cut" and not (isinstance(c.get("line"), int) and 1 <= c["line"] <= len(script))]
    checked = film.dir / "story" / "checked.txt"
    changed = checked.is_file() and [x.strip() for x in checked.read_text(encoding="utf-8-sig").splitlines() if x.strip()] != script
    if not script:
        add("story", MISSING, "no script.txt", "Skill story: write the script and have it checked.")
    elif facts is None:
        add("story", BROKEN if "facts.json" in film.bad else MISSING, film.bad.get("facts.json", "no facts.json: nobody has checked it"), "Skill story: have the facts checked by a fresh agent.")
    elif wrong or changed:
        add("story", OLD, "script.txt was changed after the fact check" if changed else f"facts.json speaks of line {', '.join(wrong)}, the script has {len(script)}", "Skill story: have the changed lines checked.")
    else:
        add("story", DONE, f"{len(script)} lines, {len(claims)} claims", "")
    yes("story", script and facts is not None, "Show the person the script, what the checker changed and what has no source.")

    # voice
    timing = film.json("timing.json")
    said = [str(x.get("text", "")).strip() for x in timing.get("lines", [])] if timing else []
    length = (timing or {}).get("seconds")
    sound = None
    if film.has("voice.wav"):
        try:
            with wave.open(str(film.dir / "voice.wav")) as w:
                sound = w.getnframes() / w.getframerate()
        except (wave.Error, EOFError):
            film.bad["voice.wav"] = "voice.wav cannot be read as a WAV file"
    odd = next((i for i, (a, b) in enumerate(zip(script, said), 1) if a != b), None)
    if "voice.wav" in film.bad or "timing.json" in film.bad:
        add("voice", BROKEN, film.bad.get("voice.wav") or film.bad["timing.json"], "Skill voice-timing.")
    elif not film.has("voice.wav") or timing is None:
        add("voice", MISSING, "no " + " and no ".join(n for n in ("voice.wav", "timing.json") if not film.has(n)), "Skill voice-timing: a recording or a made voice, then its times.")
    elif odd or len(said) != len(script):
        add("voice", OLD, f"line {odd} of the script is not what timing.json holds" if odd else f"{len(said)} lines are timed, the script has {len(script)}", "Skill voice-timing: speak the changed lines, time them again.")
    elif film.later("timing.json", "voice.wav"):
        add("voice", OLD, "voice.wav is newer than its times", "Skill voice-timing: time it again.")
    elif not isinstance(length, (int, float)) or sound > length + .1:
        add("voice", BROKEN, f"the voice lasts {sound:.1f} s, timing.json ends the film at {length}", "Skill voice-timing: time it again.")
    else:
        add("voice", DONE, f"{length:.1f} s", "")

    # shots and world
    shots = film.plan.get("shots") or []
    ready = film.ready("stills")
    lost = [f"{s.get('id')}: '{e.get('word')}' in line {e.get('line')}" for s in shots for e in s.get("events", [])
            if e.get("line") and timing and not (1 <= e["line"] <= len(said) and str(e.get("word") or "").casefold() in said[e["line"] - 1].casefold())]
    if not shots:
        add("shot list", BROKEN if "shots.json" in film.bad else MISSING, film.bad.get("shots.json", ""), "Skill blender-world: write shots.json.")
    elif isinstance(length, (int, float)) and abs(shots[-1].get("end", 0) - length) > .1:
        add("shot list", OLD, f"the last shot ends at {shots[-1].get('end')} s, the film at {length} s", "Skill blender-world: fit the shots to the new times.")
    elif lost:
        add("shot list", OLD, f"words that are no longer spoken: {'; '.join(lost[:3])}", "Skill blender-world: hang these events on words that are spoken.")
    else:
        add("shot list", DONE, f"{len(shots)} shot{'s' if len(shots) != 1 else ''}", "")
    if not ready:
        add("world", MISSING, "missing scene or clip", "Check the scene and clip paths in shots.json.")
    else:
        add("world", DONE, "", "")
    yes("stills", shots and ready, "Draw three single pictures at full size: the first, the most important, the last. Show them.")

    # films
    sources = ("script.txt", "voice.wav", "timing.json", "shots.json", "sounds.json", *film.sources)
    for name, how in (("rough", "Skill film-build: film.py rough"), ("final", "Skill film-build: film.py final")):
        newer = film.has(name + ".mp4") and film.later(name + ".mp4", *sources)
        if not film.has(name + ".mp4"):
            add(name + " film", MISSING, "", f"{how} {film.dir}")
        elif newer:
            add(name + " film", OLD, f"{newer} was changed afterwards", f"{how} {film.dir}")
        else:
            add(name + " film", DONE, "", "")
        if name == "rough":
            add(*review(film, "rough.mp4"))
            yes("rough", film.has("rough.mp4"), "Show the person rough.mp4 and what the review found.")
    add(*review(film, "final.mp4"))
    add("post", *((DONE, "", "") if film.has("post.txt") else (MISSING, "", "Skill story: title, caption and cover words.")))
    add("cover", *((DONE, "", "") if film.has("cover.png") else (MISSING, "", f"Skill film-build: film.py cover {film.dir} --at SECOND; post.txt names the second.")))
    return out


def review(film, name):
    """The step 'review of <name>'. review.json holds one film at a time; the final one needs a rough one before it."""
    step, found = f"review of {name}", film.json("review.json")
    todo = "Skill film-review, with a fresh agent, on " + name
    if "review.json" in film.bad:
        return step, BROKEN, film.bad["review.json"], todo
    if not film.has(name):
        return step, MISSING, "comes after the film", todo
    if not found or (found.get("film") != name and not (name == "rough.mp4" and found.get("film") == "final.mp4")):
        return step, MISSING, "", todo
    if found.get("film") == name and film.later("review.json", name):
        return step, OLD, f"{name} was made again afterwards", todo
    left = [p for p in found.get("problems", []) if p.get("state", "open") == "open" and p.get("bad") in ("stop", "fix")]
    if left and found.get("film") == name:
        p = left[0]
        todo = f"Repair with skill {p.get('step')}, then look at the same second again." if p.get("confirmed") else "Check this finding with film-review."
        return step, "open problems", f"{len(left)}: {p.get('from')} s, {p.get('what')}", todo
    return step, DONE, "", ""


def main():
    ap = argparse.ArgumentParser(prog="status.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--yes", choices=tuple(YES), help="write down that the person agreed")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    film = Film(a.folder)
    if not film.dir.is_dir():
        stop(f"There is no folder {a.folder}. A new film: make the folder and write brief.json into it (skill thekitiki).")
    if a.yes:
        brief = film.json("brief.json")
        if brief is None:
            stop("brief.json is missing or cannot be read; the yes is kept there.")
        if not film.ready(a.yes):
            stop(f"There is nothing to agree to yet. Check the files for {a.yes}.")
        brief["yes"] = {**(brief.get("yes") or {}), a.yes: film.mark(a.yes)}
        part = film.dir / "brief.json.part"
        part.write_text(json.dumps(brief, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        part.replace(film.dir / "brief.json")
    found = steps(film)
    left = next((s for s in found if s["state"] != DONE), None)
    if a.json:
        print(json.dumps({"film": str(film.dir), "steps": found, "next": left}, ensure_ascii=False, indent=1))
    else:
        for s in found:
            print(f"{s['step']:<20} {s['state']:<21} {s['why']}".rstrip())
        print("\nNext: " + left["next"] if left else "\nFinished: final.mp4, cover.png and post.txt are ready.")
    return 1 if left else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, TypeError, AttributeError) as error:
        stop(f"A file in the folder does not have the form of references/files.md ({type(error).__name__}: {error}).")
