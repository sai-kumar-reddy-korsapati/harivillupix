# SPDX-License-Identifier: GPL-3.0-or-later
"""The whole film in one world: a tower crane that grows with its building and is taken down by smaller cranes.

  python <blender-world>/scripts/launch.py run_scene shots.json --shot s13 --strip 45.4 49.6

Read it in this order: Story (what is where at any film second), build (which parts a shot needs), CAMERA (one way per shot).
crane.py holds the machine, city.py the place. A new voice moves the words, and everything that hangs on `say` moves with them.
"""
import json
import math
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Matrix, Vector

from kit import light, materials, parts
from kit.finish import finish
from kit.mesh import Soup
from kit.timeline import bake, film, path, spoken, through
import city
import crane
from city import FLOOR, TOP, roof
from crane import ARM_Z, BAY, FLOOR_OF_TRAY, LIFT, PIECE, STROKE, TRAY

GROUND = .25                       # top of the footing
LOW, HIGH = 10, 28                 # mast pieces before the climb we watch, and at the end
SLUNG = .7                         # height of the four chains between hook and piece
CLOSE = .18                        # gap between the head and the new piece while that rolls in
TIES = (7, 13, 19, 25)             # floors that hold the mast


def ramp(t, a, b):
    """0 before a, 1 after b, smooth between."""
    k = min(1., max(0., (t - a) / (b - a)))
    return k * k * (3 - 2 * k)


class Story:
    """Every position in the film as a function of the film second. Shots are cuts, so a value may jump where a shot begins."""

    def __init__(self, ctx):
        self.say = say = lambda line, word=None, part=0., occurrence=None: spoken(ctx, line, word, part, occurrence=occurrence)
        w = SimpleNamespace(
            out=say(12, "come"), push=say(12, "jack"), slide=say(13, "slides"), gap=say(13, "gap,"),
            close=say(13, "bolts"), taller=say(13, "taller."))
        self.w = w
        # the jack: two strokes with a new hold between them; then down onto the new piece, a finger's breadth up to free the tray, down
        p = w.push
        self.lift = through((p, 0), (p + .62, STROKE), (p + .87, STROKE), (p + 1.6, LIFT), (w.gap + .1, LIFT), (w.gap + .55, PIECE),
                            (w.close + .75, PIECE), (w.close + .85, PIECE + .05), (w.close + 1.35, PIECE + .05), (w.close + 1.5, PIECE))
        self.regrip = through((p + .64, 0), (p + .85, 2.))
        self.rolls = through((w.slide - .6, 0), (w.gap - .05, TRAY))
        self.tray_back = through((w.close + .87, 0), (w.close + 1.33, TRAY))
        self.met = w.gap + .55                                                     # the head stands on the new piece from here on

    def shot(self, t):
        return [s for s, a in SHOTS if a <= t + 1e-6][-1] if t >= 0 else SHOTS[0][0]

    def pieces(self, t):
        """How many pieces the mast has; between two whole numbers the head is on its way up."""
        s, say = self.shot(t), self.say
        if s in ("s01", "s02"):
            return 28. if s == "s01" else through((say(2, "grew,") - .15, 2), (say(2, "building.") + .1, 27))(t)
        if s == "s15":
            return through((54.8, 11), (say(14, "building"), HIGH))(t)
        if s == "s16":
            return through((58.0, HIGH), (say(15, part=.96), 25.32))(t)         # by share: "way" is spoken twice, and a word finds its first place
        return HIGH if s >= "s17" else LOW

    def neck(self, t):
        """Height of the joint under the head."""
        return GROUND + PIECE * self.pieces(t) + (self.lift(t) if self.shot(t) in ("s13", "s14") else 0)

    def floors(self, t):
        s, say = self.shot(t), self.say
        if s == "s01":
            return 27.
        if s == "s02":
            return through((say(2, "grew,") + .05, 0), (say(2, "building.") + .2, 25))(t)
        if s == "s03":
            return 1.
        if s == "s04":
            return through((say(4, "Soon") - .1, 1), (say(4, "hook,"), LOW))(t)
        if s < "s15":
            return float(LOW)
        return through((54.9, LOW), (say(14, "building") + .1, TOP))(t) if s == "s15" else float(TOP)

    def glass(self, t):
        """Floors with their glass on; it follows a few floors below."""
        s = self.shot(t)
        if s == "s15":
            if t < 56.3:
                return max(0., self.floors(t) - 6)
            return through((56.3, self.floors(56.3) - 6), (self.say(14, "done.") + .15, TOP))(t)
        return TOP if s > "s15" else max(0., self.floors(t) - 6)

    def turn(self, t):
        """Degrees the head is turned out of the line of the building."""
        s, say = self.shot(t), self.say
        if s == "s01":
            return 14 - 5 * t / 2.4
        if s == "s10":
            return through((say(9, "piece") + .1, -58), (say(9, "parks") + .1, 0))(t)
        return 2.2 if s == "s17" else 0.

    def lean(self, t):
        """Degrees the head hangs back while nothing balances the concrete; drawn a little larger than life."""
        return through((self.say(11, "slides"), -1.3), (self.say(11, "balance."), 0))(t) if self.shot(t) == "s12" else 0.

    def reach(self, t):
        """Trolley: metres from the mast."""
        s, say = self.shot(t), self.say
        if s == "s10":
            return through((say(9, "piece") + .1, 9.), (say(9, "parks") + .25, TRAY))(t)
        if s == "s12":
            return through((say(11, "slides") - .1, 8.5), (say(11, "balance."), 14.3))(t)
        return {"s01": 24., "s02": 12., "s04": 9., "s11": 7., "s13": 14.3, "s14": 14.3, "s16": 3.2, "s17": 15.7}.get(s, 14.)

    def hook(self, t):
        """Height of the hook above the ground."""
        s, say, neck = self.shot(t), self.say, self.neck(t)
        on_tray = neck + FLOOR_OF_TRAY + PIECE + SLUNG
        if s == "s10":
            down = say(9, "open")
            return through((say(9, "crane") - .4, 28.5), (say(9, "parks") - .1, on_tray + .2), (down - .3, on_tray + .2), (down + .1, on_tray),
                           (say(9, "of"), on_tray - .12), (say(9, "cage."), on_tray + .9))(t)
        if s == "s12":
            floor = roof(LOW) + PIECE + SLUNG
            return through((say(11, "it", occurrence=1) - .1, floor), (say(11, "from") + .2, floor + 1.9))(t)
        if s == "s17":
            return through((61.0, roof(TOP) + 7.5), (say(16, "roof,"), roof(TOP) + .85 + 1.2))(t)
        return {"s04": roof(LOW) + 1.9, "s13": roof(LOW) + PIECE + SLUNG + 1.9, "s14": roof(LOW) + PIECE + SLUNG + 1.9}.get(s, neck + ARM_Z - 4.2)

    def cage(self, t):
        """How far below the neck the cage still is."""
        return through((24.8, -6.6), (self.say(8, "neck,") + .25, 0))(t) if self.shot(t) == "s08" else 0.


SHOTS = []                         # (id, first second), filled from the shot list by build()


# ---- the parts a shot needs

def show(o, fn, clock):
    """Seen only while fn(t) is true, with all its children."""
    for x in (o, *o.children_recursive):
        bake(x, "hide_render", lambda t: not fn(t), clock=clock)


def tower(now, clock, paint, rng):
    """The building: a storey rises out of the one below it, the glass follows."""
    raw = [materials.cast("#aaa49a", .45), materials.cast("#98928a", .5, 1.2)]
    skin = [materials.pane("#27414c"), paint.grey, materials.painted_metal("#c4c6c4", wear=.0, dirt=.12)]
    a, b = now.floors(clock.second(1)), now.floors(clock.second(clock.frames))
    glass = max(now.glass(clock.second(1)), now.glass(clock.second(clock.frames)))
    first = city.raw_floor(raw)
    skins = [city.facade(skin, rng) for _ in range(min(5, math.ceil(glass)))]
    for k in range(math.ceil(max(a, b))):
        o = first if k == 0 else parts.copy(first, f"floor {k}")
        o.location.z = roof(k)
        bake(o, "scale", lambda t, k=k: (1, 1, max(.002, min(1., now.floors(t) - k))), clock=clock)
        show(o, lambda t, k=k: now.floors(t) > k and now.glass(t) < k + 2, clock)      # behind glass nobody sees it
        if k < glass:
            g = skins[k] if k < 5 else parts.copy(skins[k * 7 % len(skins)], f"skin {k}")
            g.location.z = roof(k)
            show(g, lambda t, k=k: now.glass(t) >= k + .5, clock)
    done = lambda t: now.floors(t) > TOP - .01 and now.glass(t) > TOP - .6
    work = city.crown([paint.orange, materials.rust(), materials.wood("plywood"), paint.zinc, paint.car], rng)
    bake(work, "location", lambda t: (0, 0, roof(now.floors(t))), clock=clock)
    show(work, lambda t: not done(t) and now.floors(t) > .5, clock)
    for k in (1, 2):
        p = city.props([paint.zinc, materials.wood("planks"), paint.orange, materials.plastic("#e0561f")], rng)
        p.name = f"props {k}"
        bake(p, "location", lambda t, k=k: (0, 0, roof(max(0, math.floor(now.floors(t) + 1e-4) - k))), clock=clock)
        show(p, lambda t, k=k: not done(t) and now.floors(t) >= k, clock)
    top = city.finished_roof([materials.cast("#b3aea4", .3), paint.grey, materials.gravel("#99958c"), paint.dark], rng)
    top.location.z = roof(TOP)
    show(top, done, clock)
    s = Soup()
    parts.boxes(s, (16, 7, .02), (23, 21, .46))
    s.object("ground slab", [raw[0]])


def mast(now, clock, paint, shot):
    """Pieces 0 to n. The one with number LOW is the red one we saw going in, and it stays red."""
    lo, hi = sorted((now.pieces(clock.second(1)), now.pieces(clock.second(clock.frames))))
    yellow, red = crane.piece("mast 0", paint), None
    crane.footing(paint)
    for k in range(math.floor(hi + 1e-6)):
        if k == LOW:
            o = red = crane.piece(f"mast {k}", paint, paint.red)
        else:
            o = yellow if k == 0 else parts.copy(yellow, f"mast {k}")
        o.location.z = GROUND + PIECE * k
        show(o, lambda t, k=k: now.pieces(t) >= k + 1 - 1e-6, clock)


def head(now, clock, paint, shot, bays=crane.ARM_BAYS):
    """The neck with everything that turns above it. Returns (neck, top, trolley, hook)."""
    root = parts.empty("joint")
    bake(root, "location", lambda t: (0, 0, now.neck(t)), clock=clock)
    crane.neck(paint, root)
    top = crane.head(paint, root, bays)
    bake(top, "rotation_euler", lambda t: (0, math.radians(now.lean(t)), math.radians(now.turn(t))), clock=clock)
    if not bays:
        return root, top, None, None
    car, rope, hook = crane.trolley(paint, top)
    bake(car, "location", lambda t: (now.reach(t), 0, ARM_Z - .1), clock=clock)
    below = lambda t: now.hook(t) - now.neck(t) - ARM_Z + .1
    bake(hook, "location", lambda t: (0, 0, below(t)), clock=clock)
    bake(rope, "scale", lambda t: (1, 1, -(below(t) + 1.15 + .3)), clock=clock)
    return root, top, car, hook


def climbing_gear(now, clock, paint, root):
    """Cage, tray, jack. The jack's foot stands on the mast, so it does not hang on the cage."""
    cage = crane.cage(paint, root)
    bake(cage, "location", lambda t: (0, 0, now.cage(t)), clock=clock)
    tray = crane.tray(paint, cage)
    in_shot = lambda t: now.shot(t) in ("s13", "s14")
    bake(tray, "location", lambda t: (TRAY - (now.rolls(t) - now.tray_back(t) if in_shot(t) else 0), 0, FLOOR_OF_TRAY), clock=clock)
    _, rod, foot = crane.jack(paint, cage)
    z = lambda t: now.neck(t) + now.cage(t)
    low = lambda t: (GROUND + PIECE * LOW - 6.92 + now.regrip(t)) if in_shot(t) else z(t) - 6.92
    foot.location = (-1.13, 0, 0)
    bake(foot, "location", lambda t: (-1.13, 0, low(t)), clock=clock)
    bake(rod, "scale", lambda t: (1, 1, max(.05, z(t) - 6.5 - low(t) - .2)), clock=clock)
    return cage


def bolts(now, clock, paint, parent, name, z0, state):
    """Four bolts at the front of a joint. state(t, i): 1 = in, 0 = hanging on its chain; it turns out first, then drops."""
    for i, (x, z) in enumerate(((-.9, z0 + .16), (-.9, z0 + .36), (.9, z0 + .16), (.9, z0 + .36))):
        o, c = crane.bolt(f"{name} {i}", paint, parent), crane.chain(f"{name} chain {i}", paint, parent)
        o.rotation_mode = "YXZ"
        side = -.2 if x < 0 else .2
        eye = (x + side * .8, -1.06, z + .05)

        def where(t, i=i, x=x, z=z, side=side):
            k = state(t, i)
            out, fall = min(1., (1 - k) / .6), max(0., (.4 - k) / .4)
            swing = .22 * math.sin(9 * t + i) * fall * math.exp(-1.6 * fall * 2)
            return (x + side * fall + swing * .1, -1.05 - .40 * out + .30 * fall, z - .52 * fall ** 1.5), (math.radians(-80) * fall, 18 * out, 0)
        bake(o, "location", lambda t, f=where: f(t)[0], clock=clock)
        bake(o, "rotation_euler", lambda t, f=where: f(t)[1], clock=clock)
        for key, n in (("location", 0), ("rotation_euler", 1), ("scale", 2)):
            def rope(t, f=where, eye=eye, n=n):
                p, r = f(t)
                a = np.array(p) + (0, -.09 * math.cos(r[0]), -.09 * math.sin(r[0]))      # the top of the bolt's head
                return parts.span(eye, tuple(2 * np.array(eye) - a))[n]             # mirrored, because the chain hangs along -z
            bake(c, key, rope, clock=clock)


def hanging_piece(paint, name, hook):
    o = crane.piece(name, paint)
    o.parent, o.location = hook, (0, 0, -SLUNG - PIECE)
    crane.slings(paint, hook, crane.LEG, SLUNG)
    return o


def ties(now, clock, paint, moving):
    """Collar and three struts at each tied floor. In the shot that shows it, the halves close and the struts swing out from the wall."""
    say = now.say
    wall = (city.X0, (-2.3, 2.6, 5.4), ((1.5, -1.62), (1.5, -1.62), (1.5, 1.62)))
    shut = through((21.75, 2.6), (say(7, "steel") + .3, 0)) if moving else (lambda t: 0)
    masters = {}
    for n in TIES:
        z = roof(n) - .14
        there = lambda t, n=n: now.shot(t) not in ("s03", "s04", "s05", "s06") and now.floors(t) >= n + 2 and now.pieces(t) * PIECE > FLOOR * n + 8
        if not (there(clock.second(1)) or there(clock.second(clock.frames))):
            continue
        for side in (-1, 1):
            o = parts.copy(masters[side], f"collar {side} {n}") if side in masters else crane.collar(paint, side)
            masters.setdefault(side, o)
            bake(o, "location", lambda t, side=side: (0, side * shut(t), z), clock=clock)
            show(o, there, clock)
        for k, (y, (cx, cy)) in enumerate(zip(wall[1], wall[2])):
            d = np.array([cx - wall[0] + .15, cy - y])
            length, final = float(np.hypot(*d)), math.atan2(d[1], d[0]) % (2 * math.pi)
            o = crane.strut(f"strut {n} {k}", paint, length)
            folded = math.radians(268 if k != 0 else 92)
            t0 = say(7, "struts") - .25 + k * .5
            swing = through((t0, folded), (t0 + .95, final)) if moving else (lambda t, f=final: f)
            o.location = (wall[0] - .15, y, z)
            bake(o, "rotation_euler", lambda t, f=swing: (0, 0, f(t)), clock=clock)
            show(o, there, clock)
            show(crane.bracket(paint, (wall[0], y, z)), there, clock)


def truck_crane(now, clock, paint):
    """The crane on wheels at the kerb sets the last block of concrete on the short arm."""
    foot = Vector((-15., -23.5, 0))
    body, boom = crane.truck(paint)
    body.location = foot
    seat = bpy.data.objects["concrete 4"]
    x = -12.75 + 4 * .62
    drop = through((5.9, 7.5), (now.say(3, "on"), 0))
    bake(seat, "location", lambda t: (0, 0, drop(t)), clock=clock)
    hinge = foot + Vector((-1.6, 0, 2.6))
    tip = Vector((x, 0, now.neck(6.1) + 14.))
    d = tip - hinge
    boom.location, boom.rotation_euler, boom.scale.x = hinge, d.to_track_quat("X", "Z").to_euler(), d.length / boom["long"]
    slack = through((now.say(3, "on") + .1, 0), (9.2, 4.))
    low = lambda t: now.neck(t) + ARM_Z + 1.9 + drop(t) + slack(t)
    parts.line("truck rope", paint.dark, .03, start=lambda t: (tip.x, tip.y, low(t)), end=tuple(tip), clock=clock)
    s = Soup()
    parts.block(s, (0, 0, .35), (.4, .35, .7))
    s.tube([(0, 0, 0), (-.5, 0, -.95)], .02, 6, 1)
    s.tube([(0, 0, 0), (.5, 0, -.95)], .02, 6, 1)
    o = s.object("truck hook", [paint.yellow, paint.zinc])
    bake(o, "location", lambda t: (tip.x, tip.y, low(t)), clock=clock)


def ghost(now, clock, root):
    """What would happen: a red outline of the head falls over backwards. The real head does not move."""
    red, g = materials.xray("#ff4a2a", edge=1.6, body=.25), parts.empty("ghost", root)
    top = bpy.data.objects["head"]
    for o in list(top.children_recursive) + [bpy.data.objects["neck"]]:
        if o.type != "MESH" or o.name.startswith(("hoist", "hook", "trolley", "cab glass", "stays")):
            continue
        c = o.copy()
        c.data = o.data.copy()
        c.data.materials.clear()
        c.data.materials.append(red)
        c.data.polygons.foreach_set("material_index", np.zeros(len(c.data.polygons), np.int32))
        c.modifiers.clear()
        c.animation_data_clear()
        bpy.context.scene.collection.objects.link(c)
        c.parent, c.visible_shadow = g, False
    say = now.say
    fall = through((say(10, "could"), 0), (say(10, "backwards."), -31), (40.0, -35))
    g.location = (-.9, 0, 0)
    for c in g.children:
        c.location = c.location + Vector((.9, 0, 0))
    bake(g, "rotation_euler", lambda t: (0, math.radians(fall(t)), 0), clock=clock)
    show(g, lambda t: t >= say(10, "could"), clock)


def roof_cranes(now, clock, paint, shot):
    """The green crane that takes the big one apart, and the orange one that takes the green one apart."""
    say, z, K, k = now.say, roof(TOP) + .06, .8, .42
    root, boom, post = crane.derrick("green crane", paint.green, paint, K)
    root.location = (10, .6, z)
    pivot = Vector((10 + .55 * K, .6, z + .75 * K))
    if shot == "s17":
        hook = bpy.data.objects["hook"]
        world = lambda t: Vector((15.7 - (crane.BOOM * K / 2 - .55 * K + .14), .6, now.hook(t) - 1.2))
        boom.parent = None
        bake(boom, "location", lambda t: tuple(world(t)), clock=clock)
        s = Soup()
        for x in (-2.2, 2.2):
            for y in (-.3, .3):
                s.tube([(0, 0, -.04), (x, y, -.9)], .02, 6)
        o = s.object("boom slings", [paint.zinc])
        o.parent = hook
        return
    if shot == "s18":
        luff = math.radians(33)
        turn = through((64.4, math.radians(-52)), (say(16, "big") + .3, math.radians(-96)))
        bake(post, "rotation_euler", lambda t: (0, 0, turn(t)), clock=clock)
        boom.rotation_euler = (0, -luff, 0)
        load = crane.arm_bay(2, paint)
        load.data.transform(Matrix.Translation((-(1 + 2.5 * BAY), 0, -ARM_Z - 1.3)))
        sink = through((65.0, 1.2), (say(16, "apart.") + .3, -5.5), (67.2, -6.6))
        reach, up = .55 * K + crane.BOOM * K * math.cos(luff), .75 * K + crane.BOOM * K * math.sin(luff)
        tip = lambda t: (10 + reach * math.cos(turn(t)), .6 + reach * math.sin(turn(t)), z + up)
        at = lambda t: (tip(t)[0], tip(t)[1], z + 2.0 + sink(t))
        length = crane.BOOM * K
    else:
        lift = through((67.3, 0), (say(17, "takes"), .2), (70.0, 1.85))
        bake(boom, "location", lambda t: (.55 * K + .12 * lift(t), 0, .75 * K + lift(t)), clock=clock)
        bake(boom, "rotation_euler", lambda t: (0, math.radians(1.5 * math.sin(2.2 * t)) * min(1, lift(t)), math.radians(3) * lift(t)), clock=clock)
        small, b2, p2 = crane.derrick("orange crane", paint.orange, paint, k)
        small.location, small.rotation_euler.z = (15.75, 4.6, z), math.radians(-90)
        luff = math.radians(45)
        b2.rotation_euler = (0, -luff, 0)
        reach, up = .55 * k + crane.BOOM * k * math.cos(luff), .75 * k + crane.BOOM * k * math.sin(luff)
        tip = lambda t: (15.75, 4.6 - reach, z + up)
        at = lambda t: (15.75, 4.6 - reach, z + .75 * K + lift(t) + .95)
        parts.line("orange stay", paint.dark, .012, start=(15.75, 4.6, z + 5.6 * k), end=tip(0))
    parts.line("small rope", paint.dark, .028, start=at, end=tip, clock=clock)
    s = Soup()
    parts.block(s, (0, 0, .08), (.16, .16, .3))
    half = (1.7, .5, -1.3) if shot == "s18" else (2.4, .28, -.7)
    for x in (-half[0], half[0]):
        for y in (-half[1], half[1]):
            s.tube([(0, 0, 0), (x, y, half[2])], .016, 6)
    o = s.object("small slings", [paint.zinc])
    bake(o, "location", at, clock=clock)
    if shot == "s18":
        load.parent = o
        load.rotation_euler.z = 0
        bake(o, "rotation_euler", lambda t: (0, 0, .12 * math.sin(.9 * t)), clock=clock)
        parts.line("green stay", paint.dark, .02, start=(10, .6, z + 5.6 * K), end=tip, clock=clock)


def traffic(now, clock, paint):
    coats = [materials.enamel(c) for c in ("#e8e8e6", "#6b1f1c", "#8f9498", "#27506e", "#1d1f22")]
    rng = np.random.default_rng(12)
    for i in range(12):
        o = city.car(coats[i % 5], paint, int(i % 4 == 3))
        o.name = f"car {i}"
        lane, way = ((-21.5, -1), (-26.2, 1))[i % 2]
        x0, v = rng.uniform(-90, 110), rng.uniform(7, 11)
        o.rotation_euler.z = 0 if way > 0 else math.pi
        bake(o, "location", lambda t, x0=x0, v=v, way=way, lane=lane: ((x0 + way * v * t + 130) % 280 - 130, lane, .02), clock=clock)
        if now.shot(clock.second(1)) == "s03":                                     # the lane is closed while the truck crane stands in it
            o.hide_render = abs(o.location.x) < 45


def car_on_jack(now, clock, paint):
    """The same push, at the kerb: the ram rises, the sill with it; the springs let the wheel hang a moment longer."""
    car, wheel, ram, body = crane.car_corner(paint)
    x, y, z = 44., -18.7, .0
    say = now.say
    up = through((28.45, .0), (say(8, "lifts") + .45, .13))
    off = through((28.55, 0), (say(8, "lifts"), .0), (say(8, "lifts") + .5, .085))
    turn = .055
    bake(car, "location", lambda t: (x, y, z + up(t) * .9), clock=clock)
    bake(car, "rotation_euler", lambda t: (0, turn * up(t), 0), clock=clock)
    bake(wheel, "location", lambda t: (x, y + .02, z + .33 + off(t)), clock=clock)
    body.location = (x - .74, y + .03, z)
    bake(ram, "location", lambda t: (x - .74, y + .03, z + .198 + up(t) * .945), clock=clock)
    return x, y


def elevator(clock, now, paint):
    """The way out: the orange crane in parts on a trolley, behind closing doors."""
    stone, brushed = materials.cast("#cfc8ba", .0), materials.brushed()
    dark, floor = materials.plastic("#17191b", rough=.4), materials.cast("#77726b", .0, 0.)
    s = Soup()
    B = parts.boxes
    B(s, [(-2.2, .1, 1.7), (2.2, .1, 1.7), (0, .1, 3.0)], [(3.0, .2, 3.4), (3.0, .2, 3.4), (1.4, .2, .9)], 0, bottom=True)
    B(s, (0, -4, -.05), (9, 8.2, .1), 1)
    B(s, (0, -4, 3.45), (9, 8.2, .1), 4, bottom=True)
    B(s, [(-.76, -.02, 1.3), (.76, -.02, 1.3), (0, -.02, 2.64)], [(.14, .28, 2.6), (.14, .28, 2.6), (1.66, .30, .14)], 2, bottom=True)
    B(s, (0, .16, .005), (1.4, .3, .02), 2)
    for x in (-3.4, -2.2, -1.0, 1.4, 2.6, 3.8):
        B(s, (x, -.003, 1.7), (.012, .01, 3.4), 3)
    # the cabin
    B(s, [(-1.05, 1.35, 1.25), (1.05, 1.35, 1.25), (0, 2.45, 1.25)], [(.06, 2.2, 2.5), (.06, 2.2, 2.5), (2.1, .06, 2.5)], 2)
    B(s, (0, 1.35, -.03), (2.1, 2.3, .08), 3)
    B(s, (0, 1.35, 2.52), (2.1, 2.3, .06), 4, bottom=True)
    for z in (.9, 1.0):
        s.tube([(-.95, 2.36, z), (.95, 2.36, z)], .018, 10, 2)
    B(s, [(-.45, 1.3, 2.485), (.45, 1.3, 2.485)], (.5, 1.5, .012), 5, bottom=True)
    B(s, (1.18, -.02, 1.2), (.16, .04, .42), 2)
    s.tube([[(1.18, -.04, 1.28), (1.18, -.055, 1.28)], [(1.18, -.04, 1.12), (1.18, -.055, 1.12)]], .032, 24, 3)
    s.tube([(1.18, -.055, 1.12), (1.18, -.058, 1.12)], .022, 24, 6)
    s.add([[(0, -.18, 2.60), (0, -.18, 2.60)], [(-.09, -.18, 2.68), (.09, -.18, 2.68)]], 6, smooth=False)          # arrow: down
    s.object("lobby", [stone, floor, brushed, dark, materials.plaster("#dcd8ce", age=0.), materials.glow("#fff1d8", 5.), materials.glow("#ffab3a", 5.)])
    shut = through((now.say(18, "one"), 0), (now.say(18, "elevator.") + .45, 1))
    for side in (-1, 1):
        d = Soup()
        B(d, (side * .35, .13, 1.29), (.70, .04, 2.58), 0)
        B(d, (side * .008, .108, 1.29), (.012, .01, 2.58), 1)
        o = d.object(f"door {side}", [brushed, dark])
        bake(o, "location", lambda t, side=side: (side * .69 * (1 - shut(t)), 0, 0), clock=clock)
    cart = Soup()
    B(cart, (0, 1.15, .2), (1.15, 1.5, .06), 0)
    for x in (-.45, .45):
        for y in (.6, 1.7):
            cart.tube([(x - .03, y, .085), (x + .03, y, .085)], .085, 20, 1)
    cart.object("cart", [materials.wood("plywood"), paint.rubber])
    k = .3
    b = Soup()                                                                     # boom in two halves, upright and leaning; legs; post; winch
    parts.truss(b, (-.33, 1.75, .25), (-.42, 2.1, 2.15), .24, 6, .032, .010, 0)
    parts.truss(b, (.02, 1.78, .25), (.06, 2.12, 2.05), .22, 6, .032, .010, 0, taper=.6)
    for x, y, h in ((.36, 1.7, 1.75), (.47, 1.72, 1.7), (.42, 1.58, 1.62)):
        beam_to = (x + .05, y + .45, .25 + h)
        parts.beam(b, (x, y, .23), beam_to, .06, mat=0)
        parts.block(b, (x, y, .27), (.12, .12, .08), 2)
    parts.beam(b, (-.45, .75, .30), (.45, .82, .30), .10, mat=0)
    parts.beam(b, (-.42, .95, .28), (.40, .92, .28), .07, mat=0)
    parts.block(b, (.12, 1.18, .30), (.62, .36, .10), 0)
    for y in (1.03, 1.33):
        b.tube([(.12 - .0, y - .012, .50), (.12, y + .012, .50)], .17, 32, 2)
    b.tube([(.12, 1.03, .50), (.12, 1.33, .50)], .10, 28, 1)
    for q in np.linspace(1.05, 1.31, 14):
        b.tube([(.12, q - .008, .50), (.12, q, .50), (.12, q + .008, .50)], [.112, .122, .112], 28, 3)
    a = np.linspace(0, 8 * math.pi, 160)
    b.tube(np.stack([-.34 + (.15 + .01 * np.sin(a * .3)) * np.cos(a), 1.18 + (.15 + .01 * np.cos(a * .37)) * np.sin(a), .25 + a / 8 / math.pi * .09], -1), .011, 8, 3)
    b.object("orange crane in parts", [paint.orange, paint.zinc, paint.dark, materials.rope()])
    light.interior(windows=[(-3.4, -4.5, 2.4)], size=(1.6, 2.2), toward=(0, 0, 1.2), sun=(-150, 30), dust=0)
    light.area_lamp((0, -2.6, 3.3), (0, -.6, 0), (2.4, 1.2), 55, "#fff0da")
    light.area_lamp((0, 1.25, 2.44), (0, 1.3, 0), (1.3, 1.5), 42, "#fff3e2")


# ---- one camera way per shot: (second, eye, target, lens)

def CAMERA(now, shot):
    say, M, R = now.say, GROUND + PIECE * LOW, roof(TOP)
    return {
        "s01": [(-.1, (-20, -56, 1.9), (6, 0, 46), 24), (2.4, (-19.4, -54, 2.3), (7, 0, 50), 24)],
        "s02": [(2.3, (-52, -92, 40), (8, 4, 14), 30), (3.7, (-52, -92, 42), (8, 4, 18), 30), (6.1, (-58, -104, 78), (9, 4, 68), 30)],
        "s03": [(5.9, (-46, -58, 8), (-7, -7, 27), 27), (9.3, (-42, -54, 9), (-6, -6, 27), 27)],
        "s04": [(9.2, (-11.5, -20.5, 2.6), (-2.5, -6, 5.5), 27), (11.2, (-15, -25, 26), (4, 0, 31), 27), (13.3, (-14, -24, 33), (5.5, 0, 35.8), 27)],
        "s05": [(13.2, (-9, -19, M + 5), (.5, 0, M + 5.2), 27), (15.5, (-3.4, -9.6, M + 3.6), (1.2, -1.6, M + 2.8), 28), (16.75, (-3.6, -6.4, M + 6.4), (9, -.4, M + 3.0), 26),
                (18.0, (-14.5, -8.4, M + 5.0), (-10.6, 0, M + 2.0), 28), (19.0, (-15.2, -8.0, M + 4.4), (-10.8, 0, M + 1.7), 28)],
        "s06": [(18.8, (-4.6, -8.6, M + 3.4), (0, -.6, M + 2.8), 32), (21.2, (-2.6, -5.0, M + .5), (-.15, -.8, M + .28), 34), (21.9, (-2.4, -4.6, M + .45), (-.2, -.8, M + .26), 34)],
        "s07": [(21.7, (-7.0, -7.5, 27.6), (.6, 0, 23.9), 29), (25.1, (-7.6, -12.5, 29.0), (2.1, 0, 23.6), 29)],
        "s08": [(24.9, (-8.5, -11.5, M - 7), (0, 0, M - 7.5), 28), (26.9, (-7.6, -10.6, M - 2.5), (0, 0, M - 3.2), 28), (28.6, (-6.4, -2.9, M - 4.6), (-1.0, 0, M - 5.3), 32)],
        "s09": [(28.4, (43.42, -21.1, .50), (43.66, -18.7, .47), 38), (29.8, (43.46, -20.85, .46), (43.66, -18.7, .45), 38)],
        "s10": [(29.6, (-6.5, -19, M + .6), (2.6, 0, M - 1.6), 27), (31.8, (-6.2, -18, M + .8), (2.4, 0, M - 1.0), 27), (34.7, (-4.4, -13.5, M - .2), (1.5, 0, M - 1.9), 28)],
        "s11": [(34.5, (-2.3, -5.0, M + .7), (-.3, -.9, M + .3), 32), (35.7, (-2.5, -5.4, M + .8), (-.3, -.9, M + .35), 32), (37.7, (-13, -40, M + 3), (-2, 0, M + 2.6), 32), (39.9, (-14, -42, M + 3), (-2.4, 0, M + 2.6), 32)],
        "s12": [(39.7, (-8, -45, M + 2.5), (.9, 0, M - .6), 31), (45.5, (-6, -42, M + 2.5), (1.2, 0, M - .2), 31)],
        "s13": [(45.3, (-1.1, -6.3, M + .95), (0, -.9, M + .12), 31), (46.9, (-1.0, -5.9, M + .85), (0, -.9, M + .1), 31), (48.35, (-6.2, -10.4, M + .4), (.45, 0, M - .1), 29), (49.4, (-6.8, -11.2, M + 1.2), (.7, 0, M + .6), 29), (50.4, (-6.7, -11.1, M + 1.2), (.75, 0, M + .6), 29)],
        "s15": [(54.5, (-60, -104, 52), (8, 4, 42), 30), (57.8, (-60, -108, 96), (9, 4, 86), 30)],
        "s16": [(57.6, (-13, -27, 113), (5, 0, 109), 27), (59.8, (-12.4, -25, 107.5), (6, 0, 104.6), 27), (61.3, (-12, -24, 106.6), (6.4, 0, 104.2), 27)],
        "s17": [(61.1, (2.2, -14.5, R + 6.2), (13.4, 1.2, R + 3.6), 27), (64.8, (3.2, -13.8, R + 5.2), (13.2, 1.2, R + 2.6), 27)],
        "s18": [(64.6, (-7, -25, R + 8.5), (8.6, -4, R + .6), 28), (67.0, (-6.4, -24.4, R + 7.4), (8.8, -4.2, R - .8), 28)],
        "s19": [(66.8, (9.2, -7.0, R + 5.4), (14.6, 2.0, R + 1.2), 29), (70.0, (10.8, -7.6, R + 5.0), (14.8, 2.0, R + 1.5), 29)],
        "s20": [(69.8, (-.22, -4.3, 1.5), (0, .4, 1.36), 33), (73.1, (-.1, -3.75, 1.47), (0, .4, 1.34), 33)],
        "s21": [(72.9, (-20, -56, 1.9), (7, 0, 50), 24), (74.9, (-19.6, -55, 2.4), (7, 0, 53), 24)],
    }[{"s14": "s13"}.get(shot, shot)] + ([(52.4, (-5.8, -10.6, M + 1.1), (.6, 0, M + .4), 29), (54.7, (-5.2, -10.0, M + 1.1), (.4, 0, M + .4), 29)] if shot in ("s13", "s14") else [])


def build(ctx):
    clock = film(ctx)
    plan = json.loads(Path(__file__).with_name("shots.json").read_text(encoding="utf-8"))
    SHOTS[:] = [(s["id"], s["start"]) for s in plan["shots"]]
    shot = [s for s, a in SHOTS if a <= ctx.start + 1e-6][-1]
    now, paint, rng = Story(ctx), crane.Paint(), np.random.default_rng(7)
    clock.camera(path(CAMERA(now, shot), sway=.0012))
    if shot == "s20":
        elevator(clock, now, paint)
        finish(bloom=.25, vignette=.3)
        return

    # the place
    city.city(paint)
    city.street(paint)
    city.site(paint, rng, now.floors(ctx.start) < 1)
    city.park()
    traffic(now, clock, paint)
    if shot == "s09":
        car_on_jack(now, clock, paint)
    tower(now, clock, paint, rng)

    # the machine
    if shot < "s19":
        mast(now, clock, paint, shot)
        root, top, car, hook = head(now, clock, paint, shot, 0 if shot == "s18" else crane.ARM_BAYS)
        ties(now, clock, paint, shot == "s07")
        if shot in ("s01", "s02") or shot >= "s08" and shot != "s09":
            climbing_gear(now, clock, paint, root)
        moving = shot in ("s11", "s13", "s14")
        w = now.w
        come, back = (lambda i: w.out - .05 + i * .22), (lambda i: w.close - .1 + i * .13)
        bolts(now, clock, paint, root, "neck bolt", 0, (lambda t, i: 1 - .12 * ramp(t, 35.2, 35.75) if i == 0 else 1.) if shot == "s11"
              else (lambda t, i: 1 - ramp(t, come(i), come(i) + .75) + ramp(t, back(i), back(i) + .5)) if moving else (lambda t, i: 1.))
        if shot == "s10":                                                          # the new piece on its way to the tray
            o, down = crane.piece("new piece", paint, paint.red, bolts=False), now.say(9, "open") + .1
            crane.slings(paint, hook, crane.LEG, SLUNG)

            def hangs(t):                                                          # on the hook, and from `down` on it stands on the tray
                a = math.radians(now.turn(t))
                z = now.hook(t) - SLUNG - PIECE if t < down else now.neck(t) + FLOOR_OF_TRAY
                return now.reach(t) * math.cos(a), now.reach(t) * math.sin(a), z
            bake(o, "location", hangs, clock=clock)
            bake(o, "rotation_euler", lambda t: (0, 0, math.radians(now.turn(t))), clock=clock)
        if shot in ("s11", "s12", "s13", "s14"):                                   # ... on the tray, then in the mast
            new = crane.piece("new piece", paint, paint.red, bolts=False)
            base = GROUND + PIECE * LOW

            def lies(t):
                if shot < "s13":
                    return TRAY, 0, now.neck(t) + FLOOR_OF_TRAY
                z = now.neck(t) - PIECE if t >= now.met else max(base, now.neck(t) + FLOOR_OF_TRAY)
                return TRAY - now.rolls(t), 0, z
            bake(new, "location", lies, clock=clock)
            low = lambda i: w.taller - .42 + i * .1
            bolts(now, clock, paint, new, "lower bolt", -.03, (lambda t, i: ramp(t, low(i), low(i) + .45)) if shot == "s14" else (lambda t, i: 0.))
        if shot in ("s12", "s13", "s14"):
            hanging_piece(paint, "balance piece", hook)
        if shot == "s11":
            ghost(now, clock, root)
        if shot == "s03":
            truck_crane(now, clock, paint)
        if shot in ("s03", "s04", "s05", "s06", "s07", "s08", "s09"):              # it waits in the yard
            o = crane.piece("waiting piece", paint, paint.red, bolts=False)
            o.location = (-5.2, -8.6, .2)
    if shot in ("s17", "s18", "s19"):
        roof_cranes(now, clock, paint, shot)

    if shot == "s21":
        light.golden_hour(azimuth=-142, height=17, haze=.0011, clouds=.42)
    else:
        light.morning(azimuth=-128, height=39, haze=.0015, clouds=.40)
    finish(exposure=.75 if shot == "s21" else .1, bloom=.18, vignette=.24, warm=.08 if shot == "s21" else None)
