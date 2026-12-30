# SPDX-License-Identifier: GPL-3.0-or-later
"""The place: the tower that is being built, the site at its foot, the street, and a city to the horizon.

Nothing here comes from a picture file. A house is a dark glass core with floors and piers laid around it: that gives real depth
and shadow in every window for a few quads. All walls of one colour are one object, so 200 houses cost about as much as ten.
"""
import math

import numpy as np

from kit import materials, place
from kit.mesh import Soup
from kit.parts import beam, block, boxes, house, panes, railing

__thekitiki__ = True        # tells run_scene to load this file afresh for every shot
X0, X1, Y0, Y1 = 5., 27., -3., 17.       # outline of the tower
FLOOR, BASE = 3.4, .25                   # height of a floor, top of the ground slab
TOP = 30                                 # floors when finished


def roof(n):
    return BASE + FLOOR * n


# ---- the tower

def columns():
    xs, ys = np.linspace(X0 + .7, X1 - .7, 5), np.linspace(Y0 + .7, Y1 - .7, 5)
    return [(x, y) for x in xs for y in ys if x in (xs[0], xs[-1]) or y in (ys[0], ys[-1])]


def raw_floor(mats):
    """One storey in the raw: columns, lift core, the slab above. Origin = top of the slab below."""
    s, cx, cy = Soup(), (X0 + X1) / 2, (Y0 + Y1) / 2
    boxes(s, [(x, y, (FLOOR - .28) / 2) for x, y in columns()], (.6, .6, FLOOR - .28))
    boxes(s, (cx, cy + 1, (FLOOR - .28) / 2), (7.5, 7, FLOOR - .28), 1)
    boxes(s, (cx, cy, FLOOR - .14), (X1 - X0, Y1 - Y0, .28), 0, bottom=True)
    boxes(s, [((X0 + X1) / 2, Y0 + .7, FLOOR - .45), ((X0 + X1) / 2, Y1 - .7, FLOOR - .45)], (X1 - X0 - 1.4, .4, .4), 0, bottom=True)
    boxes(s, [(X0 + .7, cy, FLOOR - .45), (X1 - .7, cy, FLOOR - .45)], (.4, Y1 - Y0 - 1.4, .4), 0, bottom=True)
    return s.object("raw floor", mats)


def props(mats, rng):
    """What stands in a fresh storey: steel props, boards, orange safety net along the edge."""
    s = Soup()
    P = np.array([(x, y, 0) for x in np.arange(X0 + 1.6, X1 - 1, 1.55) for y in (Y0 + 1.7, Y0 + 3.4, Y0 + 5.1)]
                 + [(x, y, 0) for x in (X0 + 1.7, X0 + 3.4) for y in np.arange(Y0 + 6.5, Y1 - 1, 1.55)])
    s.tube(np.stack([P, P + (0, 0, FLOOR - .3)], 1), .035, 6, 0)
    boxes(s, [((X0 + X1) / 2, Y0 + y, FLOOR - .33) for y in (1.7, 3.4, 5.1)], (X1 - X0 - 2, .14, .1), 1, bottom=True)
    for a, b in (((X0, Y0), (X1, Y0)), ((X0, Y1), (X0, Y0))):
        a, b = np.array(a), np.array(b)
        n = 9
        for k in range(n + 1):
            p = a + (b - a) * k / n
            beam(s, (*p, 0), (*p, 1.25), .05, mat=2)
        for z in (.6, 1.2):
            beam(s, (*a, z), (*b, z), .04, mat=2)
        for k in range(n):
            if rng.random() < .75:
                p, q = a + (b - a) * (k + .03) / n, a + (b - a) * (k + .97) / n
                t = np.linspace(0, 1, 7)
                sag = lambda z, d: [(*(p + (q - p) * u), z - d * math.sin(math.pi * u)) for u in t]
                s.add([sag(1.18, .05), sag(.62, .03), sag(.08, -.02)], 3)
    return s.object("props", mats)


def crown(mats, rng):
    """The top slab at work: guard rail, starter bars, steel, boards, a concrete bucket. Origin = top of the slab."""
    s = Soup()
    ring = [(X0 + .1, Y0 + .1, 0), (X1 - .1, Y0 + .1, 0), (X1 - .1, Y1 - .1, 0), (X0 + .1, Y1 - .1, 0), (X0 + .1, Y0 + .1, 0)]
    railing(s, ring, 1.15, 0, 2.2)
    for x, y in columns():
        a = np.arange(8) * math.pi / 4 + .39
        h = rng.uniform(.9, 1.3, 8)
        p = np.stack([x + .22 * np.sign(np.cos(a)) * np.minimum(1, abs(np.cos(a)) * 1.5), y + .22 * np.sign(np.sin(a)) * np.minimum(1, abs(np.sin(a)) * 1.5), a * 0], -1)
        s.tube(np.stack([p, p + np.stack([a * 0, a * 0, h], -1)], 1), .014, 5, 1)
        for z in (.2, .5):
            s.tube([(x - .24, y - .24, z), (x + .24, y - .24, z), (x + .24, y + .24, z), (x - .24, y + .24, z), (x - .24, y - .24, z)], .008, 4, 1)
    for k in range(3):                                                             # bundles of bars and boards
        x, y = (9., 13.6, 20.)[k], (9.5, 13.5, 1.2)[k]
        q = np.array([(x, y + .035 * i, .14 + .03 * j) for i in range(18) for j in range(5)])
        s.tube(np.stack([q, q + (6.5, 0, 0)], 1), .013, 5, 1)
        boxes(s, [(x + d, y + .3, .06) for d in (.8, 3.2, 5.6)], (.12, .9, .1), 2)
    for k in range(14):
        boxes(s, (10 + rng.uniform(-.04, .04), 4.2 + rng.uniform(-.04, .04), .12 + k * .03), (2.4, 1.2, .024), 2)
    s.tube([(22.5, 6, z) for z in (.15, .5, 1.5, 1.55)], [.25, .7, .85, .85], 28, 3)
    block(s, (17, 10.6, 1.5), (6, .25, 2.6), 4)                                      # wall form of the next core lift
    for x in np.arange(14.3, 20, .6):
        beam(s, (x, 10.42, .2), (x, 10.42, 2.8), .07, .1, 0)
    return s.object("top at work", mats)


def facade(mats, rng):
    """One storey of glass skin; origin like raw_floor. Panes, thin fins, a band before the slab."""
    s, e = Soup(), .32
    a, b, c, d = (X0 - e, Y0 - e), (X1 + e, Y0 - e), (X1 + e, Y1 + e), (X0 - e, Y1 + e)
    for p, q, n in ((a, b, 16), (b, c, 14), (c, d, 16), (d, a, 14)):
        panes(s, p, q, .32, FLOOR - .5, n, 1, rng, 0)
        p, q = np.array(p), np.array(q)
        o = np.array([(q - p)[1], -(q - p)[0]]) / np.linalg.norm(q - p)
        for k in range(n):
            m = p + (q - p) * k / n + o * .07
            wide = abs(o[1]) > .5
            boxes(s, (*m, FLOOR / 2), (.07, .22, FLOOR) if wide else (.22, .07, FLOOR), 1)
        m = (p + q) / 2 + o * .03
        L = np.linalg.norm(q - p) + .1
        for z, h in ((.08, .5), (FLOOR - .27, .5)):
            boxes(s, (*m, z if z > 1 else .1), (L, .12, h) if abs(o[1]) > .5 else (.12, L, h), 2, bottom=True)
    return s.object("glass skin", mats)


def finished_roof(mats, rng):
    """Parapet, gravel, plant room, machines, ducts, a rail for the window cleaners. Origin = top slab."""
    s, cx, cy, e = Soup(), (X0 + X1) / 2, (Y0 + Y1) / 2, .32
    for x, y, w, d in ((cx, Y0 - e + .15, X1 - X0 + 2 * e, .3), (cx, Y1 + e - .15, X1 - X0 + 2 * e, .3), (X0 - e + .15, cy, .3, Y1 - Y0), (X1 + e - .15, cy, .3, Y1 - Y0)):
        boxes(s, (x, y, .45), (w, d, 1.3), 0)
        boxes(s, (x, y, 1.13), (w + .1, d + .1, .07), 1, bottom=True)
    boxes(s, (cx, cy, .03), (X1 - X0, Y1 - Y0, .06), 2)
    boxes(s, (21, 11.5, 1.6), (8, 7, 3.2), 0)
    boxes(s, (21, 11.5, 3.25), (8.4, 7.4, .14), 1)
    boxes(s, (18.5, 7.97, 1.1), (1.0, .06, 2.1), 3)
    for x in np.arange(20, 24.4, .16):
        boxes(s, (x, 7.95, 1.9), (.04, .08, 1.2), 1)
    for x, y in ((8.5, 13), (11.6, 13), (14.6, 13), (24.2, 4)):
        boxes(s, (x, y, .95), (2.3, 1.7, 1.5), 1)
        s.tube([(x, y, 1.68), (x, y, 1.86)], .62, 28, 3)
        s.tube([(x, y, 1.8), (x, y, 1.87)], .55, 28, 1)
        boxes(s, (x, y, .12), (2.0, 1.4, .2), 3)
    s.tube([(8.5, 14.6, .5), (17, 14.6, .5)], .22, 14, 1)
    for y in (Y0 + 1.6, Y0 + 2.6):
        beam(s, (X0 + 1.5, y, .16), (X1 - 1.5, y, .16), .07, .12, 1)
    s.tube([(20, 13, 3.3), (20, 13, 7.6)], .035, 8, 1)
    return s.object("finished roof", mats)


# ---- the site and the street

def flat(s, x0, x1, y0, y1, z, mat=0, n=1):
    s.add([[(x, y, z) for x in np.linspace(x0, x1, n + 1)] for y in np.linspace(y0, y1, n + 1)], mat, smooth=False)


def site(paint, rng, open_pit):
    """Raw earth inside a fence: huts, steel, sand, timber."""
    g = Soup()
    n = 90
    x, y = np.meshgrid(np.linspace(-20, 36, n), np.linspace(-13.5, 26, n))
    z = place._n2(x, y, 5., 4, 3) * .16 + place._n2(x, y, 1.2, 3, 4) * .05 - .06
    z = np.where((abs(x) < 3.8) & (abs(y) < 3.8), np.minimum(z, .02), z)
    g.add(np.stack([x, y, np.clip(z, -.1, .22)], -1))
    earth = g.object("site", [materials.soil("brown")])
    earth.visible_shadow = False
    s = Soup()
    for a, b in (((-20, -13.8), (-7, -13.8)), ((2, -13.8), (36, -13.8)), ((-20, -13.8), (-20, 26)), ((36, -13.8), (36, 26))):      # fence with a gate
        a, b = np.array(a, float), np.array(b, float)
        m = max(1, int(np.linalg.norm(b - a) / 2.4))
        for k in range(m):
            p, q = a + (b - a) * (k + .01) / m, a + (b - a) * (k + .99) / m
            beam(s, (*p, 1.15), (*q, 1.15), .05, 2.1, 0 if k % 5 else 1)
            beam(s, (*p, 0), (*p, 2.3), .08, mat=2)
    for k, (cx, cy, cz, c) in enumerate(((-15.5, 18, 1.35, 1), (-15.5, 18, 4.0, 3), (-15.5, 21.4, 1.35, 3), (-9.0, 21.4, 1.35, 1))):          # huts
        boxes(s, (cx, cy, cz), (6., 2.5, 2.55), c)
        boxes(s, [(cx + d, cy, cz) for d in np.arange(-2.9, 3, .29)], (.07, 2.56, 2.4), c)
        boxes(s, [(cx - 1.4, cy - 1.27, cz + .3), (cx + 1.5, cy - 1.27, cz + .3)], (1.2, .06, .95), 4)
        boxes(s, (cx, cy - 1.28, cz - .15), (.9, .06, 2.1), 1 if c == 3 else 3)
    for x, y, m in ((-15, -4, 0), (-15, -2.2, 0), (-14, 3, 1)):                     # bars, pipes
        q = np.array([(x, y + .05 * i, .2 + .045 * j) for i in range(20) for j in range(8)])
        s.tube(np.stack([q, q + (8, 0, 0)], 1), .02, 5, 5)
        boxes(s, [(x + d, y + .5, .08) for d in (1, 4, 7)], (.14, 1.3, .16), 6)
    for x, y in ((-17.5, 8), (-14.6, 8.3), (-17, 11)):
        for k in range(16):
            boxes(s, (x + rng.uniform(-.06, .06), y + rng.uniform(-.06, .06), .1 + k * .06), (2.5, 1.25, .045), 6)
    s.object("site things", [paint.white, paint.car, paint.zinc, paint.orange, materials.pane(), materials.rust(), materials.wood("plywood")])
    h = Soup()
    a, r = np.meshgrid(np.linspace(0, 2 * math.pi, 40), np.linspace(0, 1, 14))
    for x, y, R, H in ((-9.5, 9.5, 2.9, 1.7), (-10.5, 14, 2.2, 1.3)):
        w = 1 + .12 * place._n2(np.cos(a) * 3 + x, np.sin(a) * 3, 2., 3, 1)
        h.add(np.stack([x + R * (1 - r) * w * np.cos(a), y + R * (1 - r) * w * np.sin(a), H * np.minimum(1, r * 1.12) ** 1.1], -1)[::-1])
    h.object("sand", [materials.sand()])


def street(paint):
    s = Soup()
    flat(s, -500, 500, -31, -17, .0, 0, 60)
    flat(s, -500, 500, -17, -13.9, .14, 1, 60)
    flat(s, -500, 500, -36, -31, .14, 1, 60)
    boxes(s, [(0, -17.1, .05), (0, -30.9, .05)], (1000, .2, .24), 2)
    boxes(s, [(x, -24, .02) for x in np.arange(-240, 240, 7.)], (3., .14, .016), 3)
    boxes(s, [(0, -19.6, .02), (0, -28.4, .02)], (480, .12, .016), 3)
    for k in range(9):
        boxes(s, (-33. + k * 1.05, -24, .021), (.55, 13., .017), 3)
    o = s.object("street", [materials.asphalt(worn=.12), materials.paving("slate", color="#8f8b84"), materials.concrete("#a8a49b"), materials.plaster("#e4e2da", age=.3)])
    o.visible_shadow = False
    p = Soup()                                                                     # lamps
    for x in np.arange(-150, 200, 27.):
        for y, d in ((-16.4, -1), (-31.6, 1)):
            p.tube([(x, y, .1), (x, y, 7.6), (x, y + d * .5, 8.3), (x, y + d * 2.2, 8.5)], [.09, .06, .05, .04], 10, 0)
            boxes(p, (x, y + d * 2.4, 8.46), (.28, .8, .1), 1, bottom=True)
    p.object("lamps", [paint.dark, paint.white])


def car(coat, paint, kind=0):
    """A car for 15 m and more away: length along x, on the road. kind 0 sedan, 1 van."""
    s = Soup()
    roofline = [(-2.2, .62, .70), (-2.1, .92, .82), (-1.45, .98, .86), (-.75, 1.42, .66), (.35, 1.46, .68), (1.15, 1.0, .84), (2.0, .82, .80), (2.2, .58, .70)]
    if kind:
        roofline = [(-2.4, .7, .86), (-2.35, 1.9, .84), (-1.9, 2.02, .82), (.9, 2.0, .82), (1.55, 1.25, .88), (2.3, 1.05, .84), (2.45, .6, .8)]
    x = np.array([p[0] for p in roofline])
    zt, wt = np.array([p[1] for p in roofline]), np.array([p[2] for p in roofline])
    u = np.linspace(x[0], x[-1], 40)
    top, w = np.interp(u, x, zt), np.interp(u, x, wt)
    belt = np.minimum(top, .95 if not kind else 1.2)
    ends = 1 - .1 * np.abs(u / u[-1]) ** 6
    ring = lambda y, z: np.stack([u, y, z], -1)
    side = .88 * ends
    s.add(np.stack([ring(-side, u * 0 + .28), ring(-side * 1.02, u * 0 + .6), ring(-side, belt), ring(-w, top - .04), ring(-w * .8, top),
                    ring(w * .8, top), ring(w, top - .04), ring(side, belt), ring(side * 1.02, u * 0 + .6), ring(side, u * 0 + .28)]), 0)
    for y in (-1, 1):                                                              # side windows lie on the slope between belt and roof
        for a, b in (((-1.15, -.25), (-.18, .75)) if not kind else ((.35, 1.15),)):
            k = np.linspace(a, b, 5)
            t, ww, bb, sd = np.interp(k, u, top), np.interp(k, u, w), np.interp(k, u, belt), np.interp(k, u, side)
            lo = np.stack([k, y * (sd + .012), bb + .03], -1)
            f = np.clip((t - .1 - bb) / np.maximum(t - .04 - bb, .01), .1, 1)
            hi = np.stack([k, y * (sd + (ww - sd) * f + .012), bb + (t - .04 - bb) * f], -1)
            s.add([lo, hi] if y < 0 else [hi, lo], 1)
    for a, b in ((((.42, 1.12), (-1.42, -.80))) if not kind else ((.95, 1.5),)):
        k = np.linspace(a, b, 5)
        t, ww = np.interp(k, u, top) + .012, np.interp(k, u, w) * .82
        s.add([np.stack([k, -ww, t], -1), np.stack([k, ww, t], -1)], 1)
    for a in (-1.38, 1.38):
        for y in (-.80, .80):
            s.tube([(a, y - .11, .33), (a, y - .1, .33), (a, y + .1, .33), (a, y + .11, .33)], [.26, .33, .33, .26], 24, 2)
            s.tube([(a, y - .115, .33), (a, y + .115, .33)], .2, 16, 3)
            s.tube([(a, y * 1.09 - .01, .35), (a, y * 1.09 + .01, .35)], .39, 24, 2)
    for x_, m in ((u[0] - .0, 4), (u[-1] + .0, 5)):
        boxes(s, [(x_, -.6, .68), (x_, .6, .68)], (.06, .3, .13), m)
    return s.object("car far", [coat, materials.pane(), paint.rubber, paint.alloy, paint.red, paint.white])


# ---- the city

WALLS = ("#cdc5b7", "#b3a48f", "#94695a", "#d6d3cb", "#8f9698", "#bfa988", "#7b7068", "#c3c1ba")


def city(paint, seed=4):
    """Blocks of 60 x 46 m with streets between them behind and beside the site, taller ones further away, then plain blocks in the haze."""
    rng = np.random.default_rng(seed)
    walls, extra, green = [Soup() for _ in WALLS], Soup(), []
    styles = ("piers", "bands", "balconies", "glass")

    def building(x, y, w, d, floors, kind):
        color = int(rng.integers(len(WALLS)))
        house(walls[color], extra, (x, y), (w, d), floors, styles[kind], rng,
              back=False, balcony_mat=1 if color % 2 else 2)
    pave = Soup()
    for i in range(-5, 6):
        for j in range(0, 7):
            bx, by = 8 + i * 75, 62 + j * 60
            boxes(pave, (bx, by, .0), (62, 47, .3))
            n = int(rng.integers(2, 4))
            edge = np.linspace(-29, 29, n + 1)
            for k in range(n):
                for row in (-1, 1):
                    w, d = edge[k + 1] - edge[k] - rng.uniform(2, 7), rng.uniform(13, 18)
                    kind = int(rng.choice(4, p=(.36, .2, .28, .16)))
                    f = int(rng.integers(3, 9)) if j < 2 else int(rng.integers(4, 15))
                    if j >= 2 and rng.random() < .16:
                        f, kind = int(rng.integers(18, 34)), int(rng.choice((0, 3, 1)))
                        w = min(w, 19)
                    building(bx + (edge[k] + edge[k + 1]) / 2, by + row * 13.2, w, d, f, kind)
            green += [(bx + x, by + y, .1) for x in np.linspace(-28, 28, 6) for y in (-25, 25) if rng.random() < .72]
    for side in (-1, 1):                                                           # the neighbours on our own street
        for k in range(5):
            x = (-52 - k * 34) if side < 0 else (62 + k * 34)
            building(x, 8, 26, 24, int(rng.integers(4, 9)), int(rng.choice((0, 1, 2))))
            boxes(pave, (x, 6, .0), (34, 40, .28))
    for c, s in zip(WALLS, walls):
        s.object("walls " + c, [materials.brick(c, wear=.2) if c == "#94695a" else materials.plaster(c, age=.22)])
    extra.object("windows and roofs", [materials.pane(), paint.grey, paint.dark, materials.gravel("#8b8782"), paint.dark])
    pave.object("pavements", [materials.concrete("#99958d", forms=False)])
    g = Soup()
    flat(g, -3200, 3200, -31, 3200, -.06, 0, 40)
    o = g.object("streets", [materials.asphalt(worn=.15)])
    o.visible_shadow = False
    far = Soup()
    a, r = np.radians(rng.uniform(-62, 62, 260)), rng.uniform(480, 1300, 260)
    h = rng.gamma(2.2, 16, 260) + 10
    boxes(far, np.stack([np.sin(a) * r, np.cos(a) * r, h / 2], -1), np.stack([rng.uniform(14, 34, 260), rng.uniform(14, 34, 260), h], -1))
    o = far.object("skyline", [materials.plaster("#9aa3a8", age=0.)])
    o.visible_shadow = False
    place.trees("round", green, scale=(.55, .95), seed=3)
    place.hills(1500, 130, arc=(-85, 85), layers=2, kind="forest")


def park():
    """Trees across the street, with a gap where the first picture looks through."""
    rng = np.random.default_rng(8)
    s = Soup()
    flat(s, -500, 500, -140, -36, .1, 0, 30)
    o = s.object("park", [materials.soil("dry", color="#6f7a3c")])
    o.visible_shadow = False
    P = [(x, y, .05) for x, y in zip(rng.uniform(-120, 150, 70), rng.uniform(-75, -39, 70)) if not -46 < x + (y + 55) * .5 < 6]
    place.trees("round", P[::2], scale=(.8, 1.1), seed=5)
    place.trees("airy", P[1::2], scale=(.8, 1.1), seed=6)
    place.trees("round", [(x, -15.4, .1) for x in list(range(-90, -22, 9)) + list(range(42, 130, 9))], scale=(.55, .7), seed=7, shadow=True)
