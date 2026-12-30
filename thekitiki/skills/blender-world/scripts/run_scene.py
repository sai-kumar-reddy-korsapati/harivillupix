# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a scene file inside Blender and draw it. Start it through launch.py.

  launch.py run_scene SCENE.py --seconds 6 [--start 0]  WHAT
  launch.py run_scene shots.json --shot s02             WHAT

WHAT is one of
  --frames 1,72,144      single pictures of these frames
  --strip 2.0 4.0        the stretch between two FILM seconds as one sheet, six pictures a second, the second written on each
  --range 1 144          numbered pictures f000001.png ... by FILM frame, so shots join; those already there are skipped
  --build-only           build and stop: errors in seconds, no drawing

--size preview (540x960) or full (1080x1920) · --out folder (default: renders beside the scene file) · --every seconds between
pictures of a strip · --samples n · --engine auto, eevee or cycles (auto tries EEVEE and falls back) · --threads n for Cycles

A scene file has  def build(ctx):  and starts from an empty file. ctx has fps, frames, start (film second of frame 1), width,
height, lines (the voice lines of the whole film, in film seconds), shot (its entry in the list), mode and rng.
"""
import argparse
import importlib.util
import os
import sys
import tempfile
import time
import zlib
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
sys.dont_write_bytecode = True
import plan as shotlist  # noqa: E402

SAMPLES = {"still": 24, "preview": 8, "full": 12}                    # EEVEE; what our finished films were drawn with
CYCLES = {"still": 48, "preview": 24, "full": 128}


def build(scene_file, shot, fps=24, size=(1080, 1920), lines=(), mode="preview"):
    """Empty Blender, fresh kit, then the scene file's build(ctx). Returns (scene, ctx)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in [m for m in sys.modules if m == "kit" or m.startswith("kit.") or getattr(sys.modules[m], "__thekitiki__", False)]:
        del sys.modules[name]
    scene = bpy.context.scene
    ctx = SimpleNamespace(fps=fps, start=shot["start"], frames=round((shot["end"] - shot["start"]) * fps), width=size[0], height=size[1],
                          lines=list(lines), shot=shot, mode=mode, rng=np.random.default_rng(zlib.crc32(shot["id"].encode())))
    scene.render.fps, scene.frame_start, scene.frame_end = fps, 1, ctx.frames
    scene.render.resolution_x, scene.render.resolution_y = size
    path = Path(scene_file).resolve()
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("scene_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    module.__thekitiki__ = True
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.build(ctx)
    scene = bpy.context.scene
    if scene.camera is None:
        raise RuntimeError("the scene made no active camera")
    return scene, ctx


def settings(scene, engine, size, kind, samples=None, threads=0):
    """Everything about drawing that a scene file must not set itself."""
    r = scene.render
    r.resolution_percentage = 100
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGB"
    r.use_motion_blur, r.motion_blur_shutter = True, .5
    if threads:
        r.threads_mode, r.threads = "FIXED", threads
    kind = "still" if kind == "still" else size
    if engine == "cycles":
        r.engine, c = "CYCLES", scene.cycles
        r.compositor_device = "CPU"  # Blender 5.2 defaults to GPU for the finish, independently of Cycles.
        c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", samples or CYCLES[kind], True, .03
        c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 6, 2, 3, 24
        return
    r.engine, e = "BLENDER_EEVEE", scene.eevee
    e.taa_render_samples, e.use_raytracing, e.motion_blur_steps = samples or SAMPLES[kind], True, 1
    e.shadow_pool_size = "512"
    if e.ray_tracing_options.resolution_scale == "1":                   # half size: a quarter less time, no difference anybody saw
        e.ray_tracing_options.resolution_scale = "2"


def pixels(file):
    im = bpy.data.images.load(str(file))
    w, h = im.size
    out = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(out)
    bpy.data.images.remove(im)
    return out.reshape(h, w, 4)


def write(array, file):
    h, w, _ = array.shape
    im = bpy.data.images.new("sheet", w, h)
    im.pixels.foreach_set(array.astype(np.float32).ravel())
    im.filepath_raw, im.file_format = str(file), "PNG"
    im.save()
    bpy.data.images.remove(im)


def eevee_works(scene):
    """Draw a stamp. launch.py reads these lines, because a missing graphics driver can end Blender without an error."""
    print("ENGINE trying EEVEE", flush=True)
    r = scene.render
    keep = r.filepath, r.resolution_percentage, r.use_motion_blur, scene.eevee.taa_render_samples
    file = Path(tempfile.mkdtemp()) / "stamp.png"
    try:
        r.filepath, r.resolution_percentage, r.use_motion_blur, scene.eevee.taa_render_samples = str(file), 10, False, 1
        bpy.ops.render.render(write_still=True)
        good = pixels(file)[..., :3].max() > .004
    except RuntimeError as error:
        print(error)
        good = False
    finally:
        r.filepath, r.resolution_percentage, r.use_motion_blur, scene.eevee.taa_render_samples = keep
        file.unlink(missing_ok=True)
        os.rmdir(file.parent)
    print("ENGINE EEVEE works" if good else "ENGINE EEVEE draws nothing here: Cycles on the processor", flush=True)
    return good


def shoot(scene, frame, file):
    scene.frame_set(frame)
    part = Path(file).with_name("part-" + Path(file).name)              # a stopped run must not leave half a picture under a good name
    scene.render.filepath = str(part)
    start = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    part.replace(file)
    return time.perf_counter() - start


def main():
    ap = argparse.ArgumentParser(prog="run_scene", formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("what")
    ap.add_argument("--shot")
    ap.add_argument("--start", type=float, default=0.)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--fps", type=int, default=24)
    todo = ap.add_mutually_exclusive_group(required=True)
    todo.add_argument("--frames")
    todo.add_argument("--strip", nargs=2, type=float, metavar=("FROM", "TO"))
    todo.add_argument("--range", nargs=2, type=int, metavar=("FIRST", "LAST"))
    todo.add_argument("--build-only", action="store_true")
    ap.add_argument("--every", type=float, default=1 / 6)
    ap.add_argument("--size", choices=("preview", "full"), default="preview")
    ap.add_argument("--engine", choices=("auto", "eevee", "cycles"), default="auto")
    ap.add_argument("--samples", type=int)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])

    what = Path(a.what).resolve()
    lines, fps, size = [], a.fps, (1080, 1920)
    if what.suffix == ".json":
        plan, lines = shotlist.read(what)
        shot = next((s for s in plan["shots"] if s["id"] == a.shot), None)
        if shot is None:
            ap.error(f"--shot must be one of {', '.join(s['id'] for s in plan['shots'])}")
        fps, size, file = plan.get("fps", 24), plan.get("size", size), what.parent / shot.get("scene", plan.get("scene", "world.py"))
    else:
        if not a.seconds:
            ap.error("a scene file needs --seconds")
        shot, file = dict(id=what.stem, start=a.start, end=a.start + a.seconds), what

    began = time.perf_counter()
    if a.size == "preview":
        size = size[0] // 2, size[1] // 2                               # before the build: the finish measures its vignette by it
    scene, ctx = build(file, shot, fps, size, lines, a.size)
    print(f"{shot['id']}: {ctx.frames} frames, {len(scene.objects)} objects, built in {time.perf_counter() - began:.1f} s", flush=True)
    if a.build_only:
        return
    kind = "still" if a.frames else a.size
    engine = "cycles" if a.engine == "cycles" else "eevee"
    settings(scene, engine, a.size, kind, a.samples, a.threads)
    if a.engine == "auto" and not eevee_works(scene):
        engine = "cycles"
        settings(scene, engine, a.size, kind, a.samples, a.threads)

    out = Path(a.out).resolve() if a.out else what.parent / "renders"
    out.mkdir(parents=True, exist_ok=True)
    r, first = scene.render, round(shot["start"] * fps)
    if a.frames:
        for f in (int(x) for x in a.frames.split(",")):
            file = out / f"{shot['id']}-{f:04d}.png"
            print(f"{shoot(scene, f, file):6.1f} s  {file}", flush=True)
    elif a.range:
        lo, hi = a.range
        left = [f for f in range(lo, hi + 1) if not (out / f"f{first + f:06d}.png").exists()]
        spent = []
        for f in left:
            spent.append(shoot(scene, f, out / f"f{first + f:06d}.png"))
            if len(spent) in (4, len(left)):                            # the first pictures also prepare the surfaces
                each = float(np.median(spent[1:] or spent))
                print(f"{len(spent)} of {len(left)} drawn, {each:.1f} s each, {each * (len(left) - len(spent)) / 60:.1f} min to go", flush=True)
        print(f"{hi - lo + 1} pictures in {out}")
    else:
        r.resolution_percentage = 50
        r.use_stamp, r.use_stamp_note, r.stamp_font_size = True, True, 22
        r.stamp_background, r.use_stamp_labels = (0, 0, 0, .7), False
        for name in ("time", "date", "frame", "camera", "lens", "scene", "marker", "filename", "render_time", "memory", "hostname", "sequencer_strip", "frame_range"):
            setattr(r, "use_stamp_" + name, False)
        lo, hi = max(a.strip[0], shot["start"]), min(a.strip[1], shot["end"] - 1 / fps)
        frames = sorted({round((lo + k * a.every) * fps) - first + 1 for k in range(int((hi - lo) / a.every + 1e-6) + 1)})
        cells, part = [], out / "strip-part.png"
        for f in frames:
            r.stamp_note_text = f"{(first + f - 1) / fps:.2f} s"
            shoot(scene, f, part)
            cells.append(pixels(part))
        part.unlink(missing_ok=True)
        cells += [np.zeros_like(cells[0])] * (-len(cells) % 6 if len(cells) > 6 else 0)
        wide = min(6, len(cells))
        rows = [np.concatenate(cells[i:i + wide], 1) for i in range(0, len(cells), wide)]
        file = out / f"{shot['id']}-strip-{lo:.2f}-{hi:.2f}.png"
        write(np.concatenate(rows[::-1], 0), file)                      # Blender keeps pictures bottom row first
        print(f"{len(frames)} pictures  {file}")


if __name__ == "__main__":
    main()
