# SPDX-License-Identifier: GPL-3.0-or-later
"""Find what jumps where two shots meet. Builds every shot, draws nothing. Start it through launch.py:

  launch.py joints shots.json

For each joint it compares three steps of one frame: the last of the shot before, the step across, the first of the shot after.
A line gives eye (m), angle (degrees), lens (mm) and the object that moves most, each as before/across/after. JUMP means: the
step across is more than 2.5 times both its neighbours, or a thing is there on one side only. Joints marked "cut" are listed,
not judged. It sees places, turns and sizes of objects; it does not see surfaces, light or a mesh that changes its shape.
"""
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE)]
import plan as shotlist  # noqa: E402
from run_scene import build  # noqa: E402


def jump(steps, tolerance):
    before, across, after = steps
    return across > 2.5 * max(before, after) + tolerance


def snapshot(scene, frame):
    """Where everything is. Names must be the same in neighbouring shots; sparks and dust carry ['loose'] and are left out."""
    scene.frame_set(frame)
    c = scene.camera
    return (c.matrix_world.copy(), c.data.lens,
            {o.name: o.matrix_world.copy() for o in scene.objects if o != c and not o.hide_render and not o.get("loose")})


def compare(samples, cut=False):
    """(text, has a jump) for the four neighbouring snapshots of one joint."""
    cams, lenses, things = zip(*samples)
    flags = []

    def measure(name, values, metric, tolerance):
        steps = tuple(metric(a, b) for a, b in zip(values, values[1:]))
        if jump(steps, tolerance):
            flags.append(name)
        return steps

    def turn(a, b):
        return math.degrees(2 * math.acos(min(1, abs(a.to_quaternion().dot(b.to_quaternion())))))

    def shift(a, b):                                    # metres, plus how far the ends of the object's own axes move
        return max((a.col[j] - b.col[j]).length for j in range(4))
    eye = measure("eye", cams, lambda a, b: (a.translation - b.translation).length, .0001)
    angle = measure("angle", cams, turn, .1)
    lens = measure("lens", lenses, lambda a, b: abs(a - b), .001)
    lost = sorted(things[1].keys() ^ things[2].keys())
    if lost:
        flags.append("on one side only: " + ", ".join(lost[:4]) + (f" and {len(lost) - 4} more" if len(lost) > 4 else ""))
    worst, name = (0., 0., 0.), "-"
    for key in sorted(set.intersection(*(set(o) for o in things))):
        poses = [o[key] for o in things]
        if all(m == poses[0] for m in poses[1:]):
            continue
        steps = measure(key, poses, shift, .0001)
        if (jump(steps, .0001), max(steps)) > (jump(worst, .0001), max(worst)):
            worst, name = steps, key

    def show(values):
        return "/".join(f"{x:.3g}" for x in values)
    state = "cut" if cut else "JUMP " + "; ".join(flags[:6]) if flags else "ok"
    return f"eye {show(eye)}  angle {show(angle)}  lens {show(lens)}  {name} {show(worst)}  {state}", bool(flags) and not cut


def main():
    file = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    plan, lines = shotlist.read(file)
    began, before, last, bad = time.monotonic(), None, None, 0
    for shot in plan["shots"]:
        if shot.get("clip"):
            before = None
            continue
        scene, ctx = build(file.parent / shot.get("scene", plan.get("scene", "world.py")), shot, plan.get("fps", 24), plan.get("size", (1080, 1920)), lines)
        if before:
            text, wrong = compare([*last, snapshot(scene, 1), snapshot(scene, 2)], shot.get("joins") == "cut")
            bad += wrong
            print(f"{before['id']} -> {shot['id']}  {text}", flush=True)
        last, before = [snapshot(scene, ctx.frames - 1), snapshot(scene, ctx.frames)], shot
    print(f"{len(plan['shots'])} shots, {bad} joints with a jump, {time.monotonic() - began:.0f} s")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
