# SPDX-License-Identifier: GPL-3.0-or-later
"""From shots.json, world.py, voice.wav and timing.json to a finished film.

  python film.py rough films/x              rough.mp4, half size
  python film.py final films/x              final.mp4, full size
  python film.py cover films/x --at 12.4    cover.png, the picture at that film second, full size
  python film.py status films/x             what is drawn, what is out of date, how much disk it takes
  python film.py clean films/x              remove recorded preview outputs and saved frames; --all includes full shots

Stop it at any time; the same command goes on where it stopped. After a change it draws only the shots whose pictures would change.

--no-captions     --only s02,s03  draw these, join nothing     --redraw s02  draw this again     --keep-pictures  keep every PNG
--samples N  --engine eevee|cycles  --threads N   for the drawing; remembered for this film until you give others (--samples 0: the usual)
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import blender
import captions as captioner

HERE = Path(__file__).resolve().parent
WORLD = HERE.parents[1] / "blender-world" / "scripts"
OURS = {"renders", "review", "voice", "rough.mp4", "final.mp4", "cover.png", "captions.png", "voice.wav", "state.json", "sounds.json", "timing.json", "shots.json", "script.txt",
        "facts.json", "brief.json", "review.json", "post.txt"}
LOUD, PEAK = -14., -1.
TAGS = "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"


def ff(*args, **more):
    return subprocess.run([blender.ffmpeg(), "-hide_banner", "-nostats", "-y", *map(str, args)], capture_output=True, **{"stdin": subprocess.DEVNULL, **more} if "input" not in more else more)


def must(run, what):
    if run.returncode:
        sys.exit(f"{what} failed:\n" + "\n".join(run.stderr.decode("utf-8", "replace").strip().splitlines()[-6:]))
    return run


def read(file, why):
    if not file.exists():
        sys.exit(f"{file} is missing: {why}")
    try:
        return json.loads(file.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        sys.exit(f"{file} is no valid JSON: {error}")


def clock(seconds):
    return f"{seconds / 3600:.1f} h" if seconds > 5400 else f"{seconds / 60:.0f} min" if seconds > 90 else f"{seconds:.0f} s"


def size_of(folder):
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) if folder.exists() else 0


class Film:
    def __init__(self, folder, kind):
        self.folder, self.kind = folder.resolve(), kind                             # kind: preview or full
        self.plan = read(self.folder / "shots.json", "the shot list is made with the blender-world skill")
        self.timing = read(self.folder / self.plan.get("timing", "timing.json"), "make it from the voice with the voice-timing skill")
        self.fps, self.size = self.plan.get("fps", 24), tuple(self.plan.get("size", (1080, 1920)))
        if kind == "preview":
            self.size = self.size[0] // 2, self.size[1] // 2
        self.out = self.folder / "renders" / kind
        self.out.mkdir(parents=True, exist_ok=True)
        self.frames = round(self.timing["seconds"] * self.fps)
        try:
            self.state = json.loads((self.out / "state.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.state = {"shots": {}, "drawing": {}}
        self.shots, at = [], 0
        for s in self.plan.get("shots") or sys.exit("shots.json holds no shots."):
            if not re.fullmatch(r"[A-Za-z0-9_-]+", s["id"]):
                sys.exit("Use letters, digits, underscores or hyphens for shot ids.")
            first, last = round(s["start"] * self.fps) + 1, round(s["end"] * self.fps)
            if first != at + 1:
                sys.exit(f"{s['id']} starts at {s['start']} s, but the shot before ends at {at / self.fps:.3f} s. Shots must follow each other; plan.py of blender-world shows every such place.")
            if last < first:
                sys.exit(f"{s['id']} ends before it starts.")
            at = last
            scene = self.folder / s.get("scene", self.plan.get("scene", "world.py"))
            self.shots.append(dict(s, first=first, last=last, many=last - first + 1, file=scene, pack=self.out / f"{s['id']}.mp4"))
        if at != self.frames:
            last = self.shots[-1]
            sys.exit(f"The film ends at {self.timing['seconds']} s (picture {self.frames}), but the last shot {last['id']} ends at {last['end']} s (picture {at}). "
                     f"Set its end to {self.frames / self.fps:g} in shots.json.")

    def save(self):
        part = self.out / "part-state.json"
        part.write_text(json.dumps(self.state, indent=1), encoding="utf-8")
        part.replace(self.out / "state.json")

    def picture(self, n):
        return self.out / f"f{n:06d}.png"

    def there(self, s):
        return [n for n in range(s["first"], s["last"] + 1) if self.picture(n).exists()]

    # ------------------------------------------------------------ is a shot still what its scene says?

    def source(self, s):
        """Hash of everything a shot could depend on. Cheap; when it changed, the scene itself is compared."""
        h = hashlib.sha256()
        if s.get("clip"):
            clip = self.folder / s["clip"]
            if not clip.exists():
                sys.exit(f"{s['id']}: the clip {clip} is missing.")
            for f in sorted(clip.iterdir()) if clip.is_dir() else [clip]:
                h.update(f"{f.name}{f.stat().st_size}{f.stat().st_mtime_ns}".encode())
            h.update(repr((s.get("clip_from", 0), s["many"], self.fps, self.size)).encode())
            return h.hexdigest()[:24]
        kit = WORLD.parent / "kit"
        for f in [*sorted(self.folder.glob("*.py")), *sorted(kit.glob("*.py")), WORLD / "run_scene.py", s["file"], self.folder / self.plan.get("timing", "timing.json")]:
            if f.exists():
                h.update(f.read_bytes())
        for f in sorted(self.folder.rglob("*")):                                    # textures and the like
            top = f.relative_to(self.folder).parts[0]
            if f.is_file() and top not in OURS and "__pycache__" not in f.parts and f.suffix not in (".py", ".mp4") and not top.startswith((".", "part-")):
                h.update(f"{f.relative_to(self.folder)}{f.stat().st_size}{f.stat().st_mtime_ns}".encode())
        own = {k: s[k] for k in s if k not in ("shows", "camera", "waits_for", "joins", "pack", "file", "events", "first", "last", "many")}
        h.update(repr((sorted(own.items(), key=str), self.fps, self.size)).encode())
        return h.hexdigest()[:24]

    def compare(self, again=()):
        """Sort the shots: what must be drawn, and forget pictures that no longer belong. Returns the shots without a finished file."""
        known = self.state["shots"]
        look = {k: v for k, v in self.state["drawing"].items() if k != "threads"}
        ask, reason = [], {}
        for s in self.shots:
            s["source"] = self.source(s)
            old = known.get(s["id"])
            if s.get("clip"):
                if old and old["source"] != s["source"]:
                    reason[s["id"]] = "the clip or its place changed"
                continue
            if not s["file"].exists():
                if not s["pack"].exists() and len(self.there(s)) < s["many"]:
                    sys.exit(f"{s['id']} has no scene file ({s['file'].name}), no \"clip\", and only {len(self.there(s))} of its {s['many']} pictures "
                             f"({self.picture(s['first']).name} to {self.picture(s['last']).name}) are in {self.out}.")
                continue
            if s["id"] in again:
                reason[s["id"]] = "you asked for it"
            elif old and old.get("drawing") != look:
                reason[s["id"]] = "other settings for the drawing"
            if not old or old["source"] != s["source"] or s["id"] in reason:
                ask.append(s)
        for gone in set(known) - {s["id"] for s in self.shots}:
            reason[gone] = "it is no longer in the shot list"
        prints = {}
        if ask:
            if not (WORLD / "run_scene.py").exists():
                sys.exit(f"The skill blender-world is not beside this one ({WORLD.parent}). Install it there; it draws the shots.")
            print(f"building {len(ask)} shot{'s' * (len(ask) > 1)} once, to see what changed", flush=True)
            for line in blender.inside(HERE / "scene_print.py", [WORLD, self.folder / "shots.json", self.kind, *[s["id"] for s in ask]], quiet=True):
                if line.startswith("PRINT "):
                    _, name, value = line.split()
                    prints[name] = value
        for s in ask:
            new, old = f"{prints[s['id']]}-{s['first']}-{s['last']}", known.get(s["id"])
            if old and old.get("print") != new and s["id"] not in reason:
                reason[s["id"]] = "the scene changed"
            s["print"] = new
        for name, why in reason.items():
            old = known.pop(name, None)
            print(f"{name}: out of date, {why}", flush=True)
            if old:
                remove_outputs(self.out, old, packs=True)
                if old.get("print") and any(self.picture(n).exists() for n in range(old["first"], old["last"] + 1)):
                    sys.exit(f"{name}: move unrecorded pictures aside before redrawing this shot.")
        for s in self.shots:
            old = known.get(s["id"])
            if old:
                old["source"] = s["source"]
            else:
                if s["pack"].exists():
                    sys.exit(f"{s['pack']} already exists without a matching record. Move it aside before building.")
                known[s["id"]] = dict(source=s["source"], print=s.get("print"), first=s["first"], last=s["last"], drawing=look)
        self.save()
        return [s for s in self.shots if not s["pack"].exists()]

    # ------------------------------------------------------------ drawing

    def draw(self, todo, keep):
        left = {s["id"]: s["many"] - len(self.there(s)) for s in todo if not s.get("clip")}
        total, each = sum(left.values()), self.state.get("seconds_each")
        if total:
            one = self.state.get("bytes_each") or self.size[0] * self.size[1] * 1.7
            need = one * max(s["many"] for s in todo) * (1 if not keep else len(todo)) + 60e6 * len(todo)
            free = shutil.disk_usage(self.out).free
            print(f"{total} pictures to draw in {sum(v > 0 for v in left.values())} shots" + (f", about {clock(total * each)} at {each:.1f} s each" if each else "")
                  + f"; needs up to {need / 1e9:.1f} GB of disk, {free / 1e9:.0f} GB free", flush=True)
            if free < need * 1.1:
                sys.exit("Not enough room on this disk. Free some, or move the film folder to a larger one.")
        for s in todo:
            if s.get("clip"):
                self.take_clip(s)
                continue
            if left[s["id"]]:
                existing = set(self.there(s))
                try:
                    self.draw_shot(s, left)
                finally:
                    record = self.state["shots"][s["id"]]
                    frames = record.setdefault("frames", [])
                    frames.extend(stamp(self.picture(n)) for n in self.there(s) if n not in existing)
                    self.save()
            self.pack(s, keep)

    def draw_shot(self, s, left):
        d = self.state["drawing"]
        cmd = [sys.executable, str(WORLD / "launch.py"), "run_scene", str(self.folder / "shots.json"), "--shot", s["id"], "--range", "1", str(s["many"]), "--size", self.kind, "--out", str(self.out)]
        for key in ("samples", "engine", "threads"):
            if d.get(key):
                cmd += ["--" + key, str(d[key])]
        before, began, log = len(self.there(s)), time.time(), self.out / f"{s['id']}.log"
        with open(log, "w", encoding="utf-8") as text:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=text, stderr=subprocess.STDOUT)
            try:
                told = 0.
                while p.poll() is None:
                    time.sleep(1)
                    done = len(self.there(s)) - before if time.time() - told > 20 else 0
                    if done > 1:
                        times = sorted(self.picture(n).stat().st_mtime for n in self.there(s))[-done:]
                        self.state["seconds_each"] = (times[-1] - times[0]) / (done - 1)
                        rest = sum(left.values()) - done
                        print(f"{s['id']}: {before + done} of {s['many']} pictures, {self.state['seconds_each']:.1f} s each, about {clock(rest * self.state['seconds_each'])} to go for all shots", flush=True)
                        told = time.time() + min(100, done)
            except BaseException:                                                   # stopped by hand: take Blender down too
                stop(p)
                self.save()
                raise
        have = self.there(s)
        if p.returncode or len(have) < s["many"]:
            said = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-14:]
            sys.exit(f"{s['id']} stopped with {len(have)} of {s['many']} pictures. The end of {log}:\n" + "\n".join(said))
        if len(have) > before:
            self.state["bytes_each"] = sum(self.picture(n).stat().st_size for n in have) / len(have)
        left[s["id"]] = 0
        print(f"{s['id']}: drawn in {clock(time.time() - began)}", flush=True)
        self.save()

    def encode(self, s, before, chain, what):
        """One shot as a nearly lossless film file (10 bit, CRF 10): the pictures can go, and another caption or sound costs no drawing."""
        with tempfile.NamedTemporaryFile(dir=self.out, suffix=".mp4", delete=False) as tmp:
            part = Path(tmp.name)
        for form in ("yuv420p10le", "yuv420p"):                                     # a few ffmpeg builds have only 8 bit
            run = ff(*before, "-an", "-vf", f"{chain}scale={self.size[0]}:{self.size[1]}:out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,format={form},{TAGS}",
                     "-frames:v", s["many"], "-r", self.fps, "-c:v", "libx264", "-preset", "fast", "-crf", "10", "-bf", "0", "-g", self.fps, "-threads", "4", part, cwd=str(self.out))
            if not run.returncode:
                break
        must(run, what)
        many = count(part)
        if many != s["many"]:
            part.unlink()
            sys.exit(f"{what}: {many} pictures came out instead of {s['many']}.")
        part.replace(s["pack"])
        self.state["shots"][s["id"]]["pack"] = stamp(s["pack"])
        self.save()

    def pack(self, s, keep):
        self.encode(s, ["-framerate", self.fps, "-start_number", s["first"], "-i", "f%06d.png"], "", f"putting the pictures of {s['id']} together")
        if not keep:
            record = self.state["shots"][s["id"]]
            remove_outputs(self.out, record, packs=False)
            record.pop("frames", None)
            self.save()

    def take_clip(self, s):
        """A film, a picture, or a folder of pictures that somebody else made: filled to the frame, cut or held to the length of the shot."""
        clip, wide, high = (self.folder / s["clip"]).resolve(), *self.size
        rest = f"scale={wide}:{high}:force_original_aspect_ratio=increase,crop={wide}:{high},"
        hold = f"tpad=stop_mode=clone:stop_duration={s['many'] / self.fps + 1},"
        if clip.is_dir():
            files = sorted(f for f in clip.iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and not f.name.startswith("."))
            if not files:
                sys.exit(f"{s['id']}: no pictures in {clip}")
            with tempfile.NamedTemporaryFile(dir=self.out, suffix=".txt", delete=False) as tmp:
                listing = Path(tmp.name)
            listing.write_text("".join("file '" + f.as_posix().replace("'", "'\\''") + f"'\nduration {1 / self.fps:.6f}\n" for f in files), encoding="utf-8")
            self.encode(s, ["-f", "concat", "-safe", "0", "-i", listing], f"setpts=N/({self.fps}*TB),{hold}{rest}", f"{s['id']} from {clip.name}")
            listing.unlink()
            length = len(files) / self.fps
        elif clip.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            self.encode(s, ["-loop", "1", "-framerate", self.fps, "-i", clip], rest, f"{s['id']} from {clip.name}")
            length = 1e9
        else:
            said = ff("-i", clip).stderr.decode("utf-8", "replace")
            found = re.search(r"Duration: (\d+):(\d+):([\d.]+)", said)
            length = (int(found[1]) * 3600 + int(found[2]) * 60 + float(found[3]) if found else 1e9) - s.get("clip_from", 0)
            if length <= 0:
                sys.exit(f"{s['id']}: \"clip_from\" lies behind the end of {clip.name}.")
            self.encode(s, ["-ss", s.get("clip_from", 0), "-i", clip], f"fps={self.fps},{hold}{rest}", f"{s['id']} from {clip.name}")
        print(f"{s['id']}: taken from {clip.name}" + (f"; it ends {s['many'] / self.fps - length:.1f} s early, its last picture stands still" if length < s["many"] / self.fps - .05 else ""), flush=True)

    # ------------------------------------------------------------ joining

    def sound(self):
        """voice, effects and music at the right loudness, as a WAV file."""
        if not (self.folder / "voice.wav").exists():
            sys.exit(f"{self.folder / 'voice.wav'} is missing: make it with the voice-timing skill.")
        raw, out = self.out / "part-mix.wav", self.out / "part-loud.wav"
        run = subprocess.run([sys.executable, str(HERE / "sounds.py"), "mix", str(self.folder), str(raw)], stdin=subprocess.DEVNULL, capture_output=True)
        said = (run.stdout + run.stderr).decode("utf-8", "replace").strip()
        if run.returncode or not raw.exists():
            sys.exit(said or "The sound could not be mixed.")
        if said:
            print(said, flush=True)
        now, _ = loudness(raw)
        if now < -60:
            sys.exit("voice.wav is silent.")
        gain = LOUD - now
        for _ in range(4):                                                          # peaks are held on four times as many samples, because they lie between two
            must(ff("-i", raw, "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit={10 ** (-1.7 / 20):.4f}:attack=3:release=80:level=false,aresample=48000", "-c:a", "pcm_s24le", out), "setting the loudness")
            got, _ = loudness(out)
            if abs(got - LOUD) < .2:
                break
            gain += LOUD - got
        raw.unlink()
        return out

    def join(self, name, with_captions):
        rough = self.kind == "preview"
        sound = self.sound()
        listing, part, seconds = self.out / "part-shots.txt", self.folder / f"part-{name}", self.frames / self.fps
        listing.write_text("".join(f"file '{s['pack'].name}'\n" for s in self.shots), encoding="utf-8")
        rows = captioner.pieces(self.timing["lines"], self.timing["seconds"]) if with_captions else []
        cmd = ["-f", "concat", "-i", listing.name, "-i", sound]
        chain, feed = f"[0:v]setpts=N/({self.fps}*TB),format=yuv420p,{TAGS}[v]", None
        if rows:
            scale = self.size[1] / 1920
            pictures, wide, high = captioner.draw([t for _, _, t in rows], scale, self.out)
            cmd += ["-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{wide}x{high}", "-framerate", self.fps, "-i", "-"]
            x, y = (self.size[0] - wide) // 2, round(captioner.BOTTOM * scale) - high
            chain += f";[2:v]scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[c];[v][c]overlay={x}:{y}:format=yuv420,format=yuv420p,{TAGS}[v2]"
            nothing, spans = bytes(wide * high * 4), [(round(a * self.fps), max(round(a * self.fps) + 1, round(b * self.fps)), k) for k, (a, b, _) in enumerate(rows)]

            def feed():
                now = 0
                for n in range(self.frames):
                    while now < len(spans) and n >= spans[now][1]:
                        now += 1
                    yield pictures[spans[now][2]] if now < len(spans) and n >= spans[now][0] else nothing
        cmd += ["-filter_complex", chain, "-map", "[v2]" if rows else "[v]", "-map", "1:a", "-frames:v", self.frames, "-r", self.fps, "-t", f"{seconds:.6f}",
                "-c:v", "libx264", "-preset", "veryfast" if rough else "slow", "-crf", 22 if rough else 17, "-maxrate", "6M" if rough else "18M", "-bufsize", "12M" if rough else "36M",
                "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", self.fps * 2, "-threads", "4", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", part]
        log = self.out / "join.log"
        with open(log, "wb") as text:
            p = subprocess.Popen([blender.ffmpeg(), "-hide_banner", "-nostats", "-y", *map(str, cmd)], stdin=subprocess.PIPE if rows else subprocess.DEVNULL, stdout=text, stderr=text, cwd=str(self.out))
            try:
                if rows:
                    try:
                        for frame in feed():
                            p.stdin.write(frame)
                        p.stdin.close()
                    except (BrokenPipeError, OSError):
                        pass
                p.wait()
            except BaseException:
                stop(p)
                raise
        if p.returncode:
            sys.exit("Joining failed:\n" + "\n".join(log.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-8:]))
        good = self.check(part)
        final = self.folder / (name if good else f"faulty-{name}")
        if good:
            self.keep_reviewed(final)
        part.replace(final)
        for f in (listing, sound, log):
            f.unlink(missing_ok=True)
        print(f"{final}  {seconds:.2f} s, {self.frames} pictures, {self.size[0]}x{self.size[1]}, {final.stat().st_size / 1e6:.1f} MB" + (f", {len(rows)} captions" if rows else ", no captions"))
        return good

    def keep_reviewed(self, film):
        """The film that a review speaks of stays as review/before-N.mp4, so that old and new can be laid side by side."""
        review = self.folder / "review.json"
        try:
            told = json.loads(review.read_text(encoding="utf-8-sig")).get("film")
        except (OSError, ValueError, AttributeError):
            return
        if not film.exists() or told != film.name or film.stat().st_mtime > review.stat().st_mtime:        # a newer film has not been reviewed yet
            return
        folder = self.folder / "review"
        folder.mkdir(exist_ok=True)
        many = [int(m[1]) for m in (re.fullmatch(r"before-(\d+)\.mp4", f.name) for f in folder.iterdir()) if m]
        old = folder / f"before-{max(many, default=0) + 1}.mp4"
        film.replace(old)
        print(f"the reviewed film is kept as {old}", flush=True)

    def check(self, file):
        """Look at the joined file itself, not at what should be in it."""
        bad, said = [], ff("-i", file).stderr.decode("utf-8", "replace")
        small = must(ff("-i", file, "-map", "0:v", "-vf", "scale=18:32:flags=area,format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"), "reading the film again").stdout
        many = len(small) // 576
        if many != self.frames:
            bad.append(f"{many} pictures instead of {self.frames}")
        light = [max(small[k * 576:k * 576 + 288] + small[k * 576 + 378:(k + 1) * 576]) for k in range(many)]      # without the rows where captions stand
        black = [k for k, v in enumerate(light) if v < 26]
        joints = {s["first"] - 1 for s in self.shots} | {s["last"] - 1 for s in self.shots}
        if black:
            at = [k for k in black if k in joints]
            (bad if at or len(black) < self.fps else []).append(f"{len(black)} black pictures, the first at {black[0] / self.fps:.2f} s" + (f", {len(at)} of them at a joint" if at else ""))
        if len(black) == many:
            bad.append("every picture is black")
        for wanted, text in ((r"Video: h264 \(High\)", "H.264 High"), (r"yuv420p\(tv, bt709", "yuv420p with bt709 tags"), (rf"{self.size[0]}x{self.size[1]}", "the right size"),
                             (rf" {self.fps} fps", f"{self.fps} pictures a second"), (r"Audio: aac.*48000 Hz, stereo", "48 kHz stereo AAC")):
            if not re.search(wanted, said):
                bad.append(f"the file is not {text}")
        found = re.search(r"Duration: (\d+):(\d+):([\d.]+)", said)
        length = int(found[1]) * 3600 + int(found[2]) * 60 + float(found[3]) if found else 0
        if abs(length - self.timing["seconds"]) > 1.5 / self.fps:
            bad.append(f"it lasts {length:.2f} s, the voice {self.timing['seconds']:.2f} s")
        with open(file, "rb") as f:
            head = f.read(64)
        if b"moov" not in head:
            bad.append("the index is not at the front (fast start)")
        loud, peak = loudness(file)
        if abs(loud - LOUD) > 1:
            bad.append(f"loudness {loud:.1f} LUFS instead of {LOUD:.0f}")
        if peak > PEAK:
            bad.append(f"true peak {peak:.1f} dB, above {PEAK:.0f}")
        print(f"loudness {loud:.1f} LUFS, true peak {peak:.1f} dB, darkest picture {min(light) if light else 0} of 255 at {light.index(min(light)) / self.fps if light else 0:.2f} s")
        for x in bad:
            print("FAULT:", x)
        return not bad


def stop(p):
    """End a process and what it started: Blender runs below launch.py."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    else:
        run = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout
        pairs, mine = [tuple(map(int, x.split())) for x in run.splitlines()], [p.pid]
        for one in mine:
            mine += [a for a, b in pairs if b == one]
        for one in reversed(mine):
            try:
                os.kill(one, 15)
            except OSError:
                pass
    p.wait()


def count(file):
    run = must(ff("-i", file, "-map", "0:v", "-c", "copy", "-f", "framecrc", "-"), f"reading {file}")
    return sum(not x.startswith(b"#") for x in run.stdout.splitlines())


def loudness(file):
    """(LUFS, true peak in dB) of a file, measured by ffmpeg after EBU R128."""
    said = must(ff("-i", file, "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"), f"measuring {file}").stderr.decode("utf-8", "replace")
    tail = said[said.rindex("Summary:"):]
    def number(text):
        return float(text.replace("inf", "99")) if "nan" not in text else -99.
    return number(re.search(r"I:\s+(-?[\d.]+|-?inf|nan)", tail)[1]), number(re.search(r"Peak:\s+(-?[\d.]+|-?inf|nan)", tail)[1])


def cover(folder, at):
    film = Film(folder, "full")
    n = min(max(1, int(at * film.fps + 1e-6) + 1), film.frames)
    s = next(s for s in film.shots if n <= s["last"])
    out, part = film.folder / "cover.png", film.folder / "part-cover.png"
    known = film.state["shots"].get(s["id"])
    fresh = known and known["source"] == film.source(s)
    if fresh and film.picture(n).exists():
        must(ff("-i", film.picture(n), part), "the cover")
    elif fresh and s["pack"].exists():
        must(ff("-i", s["pack"], "-vf", f"select=eq(n\\,{n - s['first']}),scale=in_color_matrix=bt709:out_range=pc,format=rgb24", "-frames:v", "1", part), "the cover")
    elif s.get("clip") or not s["file"].exists():
        sys.exit(f"{s['id']} is made from other pictures: run film.py final first, then the cover.")
    else:
        if not (WORLD / "launch.py").exists():
            sys.exit(f"The skill blender-world is not beside this one ({WORLD.parent}). Install it there; it draws the shots.")
        d = film.state["drawing"]
        extra = [x for key in ("samples", "engine", "threads") if d.get(key) for x in ("--" + key, str(d[key]))]
        k = n - s["first"] + 1
        run = subprocess.run([sys.executable, str(WORLD / "launch.py"), "run_scene", str(film.folder / "shots.json"), "--shot", s["id"], "--frames", str(k), "--size", "full", "--out", str(film.out), *extra],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
        drawn = film.out / f"{s['id']}-{k:04d}.png"
        if run.returncode or not drawn.exists():
            sys.exit("The cover could not be drawn:\n" + "\n".join((run.stdout + run.stderr).strip().splitlines()[-10:]))
        drawn.replace(part)
    part.replace(out)
    print(f"{out}: second {(n - 1) / film.fps:.2f}, shot {s['id']}, {film.size[0]}x{film.size[1]}")


def status(folder):
    for kind in ("preview", "full"):
        film = Film(folder, kind)
        known = film.state["shots"]
        print(f"{kind}: {size_of(film.out) / 1e6:.0f} MB")
        for s in film.shots:
            old, have = known.get(s["id"]), len(film.there(s))
            text = "finished" if s["pack"].exists() and old else f"{have} of {s['many']} pictures" if have else "not drawn"
            print(f"  {s['id']}  {s['start']:6.2f} to {s['end']:6.2f}  {text}" + ("; its files changed, the next run compares the scene" if old and old["source"] != film.source(s) else ""))


def stamp(file):
    stat = file.stat()
    return [file.name, stat.st_size, stat.st_mtime_ns, stat.st_ino]


def remove_outputs(directory, shot, packs):
    """Only remove files we wrote and which have not since been replaced."""
    for saved in [*shot.get("frames", []), shot.get("pack") if packs else None]:
        if not saved or not re.fullmatch(r"f[0-9]{6}\.png|[A-Za-z0-9_-]+\.mp4", saved[0]):
            continue
        file = directory / saved[0]
        if not file.is_symlink() and file.is_file() and stamp(file) == saved:
            file.unlink()


def clean(folder, everything):
    base = folder / "renders"
    if base.is_symlink():
        sys.exit("Cannot clean a linked renders folder.")
    before = size_of(base)
    for directory in (base / "preview", base / "full"):
        state = directory / "state.json"
        if directory.is_symlink() or state.is_symlink() or not state.is_file():
            continue
        for shot in read(state, "render records")["shots"].values():
            remove_outputs(directory, shot, packs=everything or directory.name == "preview")
    print(f"{(before - size_of(base)) / 1e6:.0f} MB freed")


def main():
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("do", choices=("rough", "final", "cover", "status", "clean"))
    ap.add_argument("film", type=Path)
    ap.add_argument("--at", type=float, help=argparse.SUPPRESS)
    ap.add_argument("--no-captions", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--only", help=argparse.SUPPRESS)
    ap.add_argument("--redraw", default="", help=argparse.SUPPRESS)
    ap.add_argument("--keep-pictures", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--all", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--samples", type=int, help=argparse.SUPPRESS)
    ap.add_argument("--threads", type=int, help=argparse.SUPPRESS)
    ap.add_argument("--engine", choices=("auto", "eevee", "cycles"), help=argparse.SUPPRESS)
    a = ap.parse_args()
    if not a.film.is_dir():
        sys.exit(f"{a.film} is no folder.")
    if a.do == "cover":
        return cover(a.film, a.at) if a.at is not None else ap.error("cover needs --at with a film second")
    if a.do == "status":
        return status(a.film)
    if a.do == "clean":
        return clean(a.film, a.all)
    film = Film(a.film, "preview" if a.do == "rough" else "full")
    for key in ("samples", "engine", "threads"):
        if getattr(a, key) is not None:
            film.state["drawing"][key] = getattr(a, key)
    film.state["drawing"] = {k: v for k, v in film.state["drawing"].items() if v and v != "auto"}
    ids = {s["id"] for s in film.shots}
    only, again = (set(filter(None, (x or "").split(","))) for x in (a.only, a.redraw))
    if (only | again) - ids:
        sys.exit(f"No such shot: {', '.join(sorted((only | again) - ids))}. There are {', '.join(s['id'] for s in film.shots)}.")
    todo = film.compare(again)
    film.draw([s for s in todo if not only or s["id"] in only], a.keep_pictures)
    if only:
        print("drawn; joined nothing because of --only")
        return
    return not film.join(a.do + ".mp4", not a.no_captions)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    signal.signal(signal.SIGTERM, signal.default_int_handler)                       # an agent that stops us must not leave Blender running
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("\nStopped. The same command goes on from here.")
