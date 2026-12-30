# SPDX-License-Identifier: GPL-3.0-or-later
"""The machine: a tower crane that climbs, its cage, its jack, the ties, and the smaller cranes that take it down.

Metres. The mast stands on the origin, the long arm points along +x, the cage is open towards +x, the jack sits on the -x side.
Each function builds one part around its own origin and returns the object, or an empty that carries several. Nothing here knows
the time; world.py moves the parts. The order of movements is in world.py, class Story.
"""
import math

import numpy as np

from kit import materials
from kit.mesh import Soup
from kit.parts import beam, block, child, empty, hexhead, lathe, railing, truss

__thekitiki__ = True        # tells run_scene to load this file afresh for every shot
LEG = .9                 # half the mast's width, centre to centre of its legs
PIECE = 4.               # height of one mast piece
POST = 1.45              # half the cage's width
CAGE_LOW = -9.2          # lower end of the cage, below the neck
LIFT = 4.3               # how far the jack raises the head: one piece and a hand's breadth
STROKE = LIFT / 2        # the jack does it in two strokes
TRAY = 3.15              # where the new piece waits, metres out from the middle of the mast
FLOOR_OF_TRAY = -4.18    # its lower end there, below the neck
ARM_Z = 2.7              # lower edge of the long arm above the neck
ARM_BAYS, BAY = 9, 4.5   # the arm is nine lengths of 4.5 m
APEX = 9.6


class Paint:
    """The colours tell the parts apart: yellow = crane, blue-green = cage, red = the new piece, cream = the jack."""

    def __init__(self):
        coat = materials.painted_metal
        self.yellow = coat("#e2a012", wear=.10, dirt=.30)
        self.red = coat("#c9361c", wear=.06, dirt=.16)
        self.cage = coat("#17616b", wear=.10, dirt=.28)
        self.cream = coat("#e6dfcf", wear=.05, dirt=.25)
        self.tie = coat("#c9361c", wear=.12, dirt=.30)
        self.white = coat("#e9e9e4", wear=.03, dirt=.22)
        self.green = coat("#2d7a45", wear=.10, dirt=.25)
        self.dark = coat("#33383c", wear=.12, dirt=.35)
        self.orange = coat("#d9641b", wear=.08, dirt=.22)
        self.car = materials.enamel("#1f4f78")
        self.tyre = materials.plastic("#1a1a1b", rough=.75, dust=.12)
        self.trim = materials.plastic("#141618", rough=.5)
        self.alloy = materials.steel("#c3c7ca", rough=.28, scratches=.1)
        self.grey = coat("#a4a8a8", wear=.03, dirt=.22)
        self.steel = materials.steel("#a9adb0", rough=.38)
        self.chrome = materials.steel("#dfe3e6", rough=.18, scratches=.2)
        self.zinc = materials.steel("#8f9599", rough=.5)
        self.concrete = materials.cast("#a39d93", .5)
        self.rubber = materials.rubber()
        self.glass = materials.glass("#b9d3d6")
        self.lamp = materials.glow("#ff3a22", 6.)


# ---- mast

def piece(name, paint, coat=None, bolts=True):
    """One mast piece; origin in the middle of its lower end. Four legs with sleeves, zigzag bracing, ladder, and on the -x side the two lugs the jack pushes on."""
    s, L, H = Soup(), LEG, PIECE
    for x in (-L, L):
        for y in (-L, L):
            beam(s, (x, y, 0), (x, y, H), .19)
            for z in (0, H - .42):
                beam(s, (x, y, z + .012), (x, y, z + .408), .29)
            if bolts:
                for z in (.13, .29):
                    hexhead(s, (x, y - .145, z), mat=1)
                    hexhead(s, (x, y + .145, z), (0, 1, 0), mat=1)
    corner = [(-L, -L), (L, -L), (L, L), (-L, L)]
    for k in range(4):
        (ax, ay), (bx, by) = corner[k], corner[(k + 1) % 4]
        for z in (.5, H - .5):
            beam(s, (ax, ay, z), (bx, by, z), .10)
        beam(s, (ax, ay, H / 2), (bx, by, H / 2), .07)
        s.tube([[(ax, ay, .5), (bx, by, H / 2)], [(bx, by, H / 2), (ax, ay, H - .5)]], .042, 10)
        for px, py, z in ((ax, ay, .5), (bx, by, H / 2), (ax, ay, H - .5)):      # gusset plates where the bracing meets the leg
            qx, qy = (bx, by) if (px, py) == (ax, ay) else (ax, ay)
            u = np.array([qx - px, qy - py]) / (2 * L)
            beam(s, (px + u[0] * .08, py + u[1] * .08, z), (px + u[0] * .30, py + u[1] * .30, z), .035, .30)
    for z in (1., 3.):                                                             # push lugs
        beam(s, (-L, -L, z), (-L, L, z), .16, .2)
        block(s, (-L - .20, 0, z), (.40, .34, .16))
        for y in (-.14, .14):
            beam(s, (-L - .28, y, z - .1), (-L - .04, y, z - .34), .04, .1)
    for y in (.32, .72):                                                           # ladder
        beam(s, (.62, y, .05), (.62, y, H - .05), .05, .03, 2)
    s.tube([[(.62, .32, z), (.62, .72, z)] for z in np.arange(.2, H, .3)], .014, 6, 2)
    return s.object(name, [coat or paint.yellow, paint.zinc, paint.zinc])


def footing(paint):
    s = Soup()
    block(s, (0, 0, -.45), (6.4, 6.4, 1.3))
    for x in (-LEG, LEG):
        for y in (-LEG, LEG):
            block(s, (x, y, .22), (.5, .5, .06), 1)
    return s.object("footing", [paint.concrete, paint.zinc])


# ---- what turns on top

def neck(paint, parent):
    """The part that does not turn: a short frame on the mast's legs and the big ring. Origin = the joint."""
    s, L = Soup(), LEG
    for x in (-L, L):
        for y in (-L, L):
            beam(s, (x, y, .012), (x, y, .95), .29)
            beam(s, (x, y, .9), (x * .45, y * .45, .9), .2, .3)
    for a, b in (((-L, -L), (L, -L)), ((L, -L), (L, L)), ((L, L), (-L, L)), ((-L, L), (-L, -L))):
        beam(s, (*a, .82), (*b, .82), .22, .34)
    s.tube([(0, 0, .92), (0, 0, .98), (0, 0, .98), (0, 0, 1.12)], [1.38, 1.38, 1.24, 1.24], 64)
    s.tube([(0, 0, 1.12), (0, 0, 1.30)], 1.30, 64, 1)
    a = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    for k in a:                                                                    # teeth of the ring the motor runs on
        c = np.array([math.cos(k), math.sin(k), 0])
        beam(s, c * 1.33 + (0, 0, 1.13), c * 1.33 + (0, 0, 1.29), .05, .07, 1)
    for k in a[::2]:
        hexhead(s, (math.cos(k) * 1.31, math.sin(k) * 1.31, .98), (0, 0, 1), .032, .035, 1)
    return child(s, "neck", [paint.yellow, paint.zinc], parent)


def arm_bay(k, paint):
    """Length k of the long arm: two lower chords, one upper, zigzag between."""
    s, x0, x1 = Soup(), 1. + k * BAY, 1. + (k + 1) * BAY
    top = lambda x: ARM_Z + 1.35 - .45 * max(0, (x - 14) / 27)                      # it gets lower towards the tip
    for y in (-.62, .62):
        beam(s, (x0, y, ARM_Z), (x1, y, ARM_Z), .13)
    beam(s, (x0, 0, top(x0)), (x1, 0, top(x1)), .14)
    n = 3
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        m = (a + b) / 2
        for y in (-.62, .62):
            s.tube([[(a, y, ARM_Z), (m, 0, top(m))], [(m, 0, top(m)), (b, y, ARM_Z)]], .034, 8)
        s.tube([[(a, -.62, ARM_Z), (a, .62, ARM_Z)], [(a, -.62, ARM_Z), (b, .62, ARM_Z)]], .026, 8)
    for x in (x0 + .12, x1 - .12):
        for y in (-.62, .62):
            beam(s, (x, y - .1, ARM_Z), (x, y + .1, ARM_Z), .2, .2, 1)
    beam(s, (x0, 0, top(x0) + .09), (x1, 0, top(x1) + .09), .03, .05, 1)              # safety line along the top
    return s.object(f"arm {k}", [paint.yellow, paint.zinc])


def cab(paint, parent):
    """The driver's room at the side of the arm: frame, big panes, seat, desk. Nobody sits in it."""
    s, (x0, x1), (y0, y1), (z0, z1) = Soup(), (.2, 2.0), (-2.45, -.95), (1.62, 3.85)
    block(s, ((x0 + x1) / 2, (y0 + y1) / 2, z0), (x1 - x0, y1 - y0, .14))
    block(s, ((x0 + x1) / 2, (y0 + y1) / 2, z1), (x1 - x0 + .2, y1 - y0 + .16, .12))
    block(s, ((x0 + x1) / 2, (y0 + y1) / 2, z1 + .09), (x1 - x0 - .1, y1 - y0 - .1, .08), 2)
    for x in (x0, x1):
        for y in (y0, y1):
            beam(s, (x, y, z0), (x, y, z1), .08)
    block(s, (x0 + .21, y0, (z0 + z1) / 2), (.42, .05, z1 - z0))                   # closed rear part of the side wall
    for z in np.arange(z0 + .35, z0 + 1.0, .09):
        block(s, (x0 + .22, y0 - .03, z), (.26, .03, .045), 2)                      # air slots
    beam(s, (x0 + .43, y0 - .09, z0 + .2), (x0 + .43, y0 - .09, z1 - .35), .035, mat=2)   # grab rail
    block(s, (x0 - .03, y0 + .55, z0 + 1.0), (.03, .72, 1.75), 2)                  # door frame, door, its window
    block(s, (x0 - .045, y0 + .55, z0 + 1.0), (.03, .64, 1.67))
    block(s, (x0 - .06, y0 + .55, z0 + 1.42), (.02, .46, .66), 2)
    block(s, (x0 - .08, y0 + .80, z0 + .95), (.05, .04, .16), 1)
    block(s, (x0 + .5, y1 - .4, z1 + .3), (.8, .6, .38))                            # cooling unit on the roof
    block(s, (x0 + .09, y1 - .4, z1 + .3), (.03, .48, .26), 2)
    block(s, ((x0 + x1) / 2, y0, z0 + .28), (x1 - x0 - .01, .044, .46))
    block(s, (x0, (y0 + y1) / 2, (z0 + z1) / 2), (.05, y1 - y0, z1 - z0))
    block(s, (x1, (y0 + y1) / 2, z0 + .2), (.05, y1 - y0, .34))
    block(s, ((x0 + x1) / 2, y1, (z0 + z1) / 2), (x1 - x0, .05, z1 - z0))
    for a, b in (((x0 + .43, y0, z0 + .52), (x1, y0, z0 + .52)), ((x1, y0, z0 + .4), (x1, y1, z0 + .4)), ((x1 - .62, y0, z0 + .5), (x1 - .62, y0, z1))):
        beam(s, a, b, .06, mat=2)
    block(s, (x0 + .75, -1.7, z0 + .5), (.5, .55, .14), 2)                          # seat
    block(s, (x0 + .52, -1.7, z0 + 1.0), (.12, .52, .95), 2)
    for y in (-2.05, -1.35):
        block(s, (x0 + .95, y, z0 + .68), (.5, .16, .2), 2)
    s.tube([(x1 + .06, y0 - .1, z1 - .1), (x1 + .06, y1 + .1, z1 - .1)], .02, 8, 2)
    child(s, "cab", [paint.white, paint.zinc, paint.dark], parent)
    g = Soup()
    g.add([[(x0 + .42, y0 - .01, z0 + .5), (x1, y0 - .01, z0 + .5)], [(x0 + .42, y0 - .01, z1 - .06), (x1, y0 - .01, z1 - .06)]], smooth=False)
    g.add([[(x1 + .01, y0, z0 + .4), (x1 + .01, y1, z0 + .4)], [(x1 + .01, y0, z1 - .06), (x1 + .01, y1, z1 - .06)]], smooth=False)
    child(g, "cab glass", [paint.glass], parent)


def head(paint, parent, bays=ARM_BAYS):
    """Everything that turns: deck, cab, peak, the long arm, the short arm with its concrete, the stays. Origin = the joint."""
    top = empty("head", parent)
    s = Soup()
    block(s, (0, 0, 1.42), (3.5, 3.2, .2))
    railing(s, [(1.2, 1.55, 1.52), (-1.7, 1.55, 1.52), (-1.7, -1.55, 1.52), (0, -1.55, 1.52)], 1.05)
    for x in (-.75, .75):                                                          # the peak
        for y in (-.6, .6):
            beam(s, (x, y, 1.5), (x * .16, y * .3, APEX), .17)
    z = np.linspace(1.6, APEX - .5, 8)
    w = lambda t: (.75 - .63 * (t - 1.5) / (APEX - 1.5), .6 - .42 * (t - 1.5) / (APEX - 1.5))
    for i, (a, b) in enumerate(zip(z, z[1:])):
        (xa, ya), (xb, yb), k = w(a), w(b), 1 if i % 2 else -1
        for y in (-1, 1):
            s.tube([(-k * xa, y * ya, a), (k * xb, y * yb, b)], .035, 8)
            s.tube([(-xb, y * yb, b), (xb, y * yb, b)], .03, 8)
        for x in (-1, 1):
            s.tube([(x * xa, -k * ya, a), (x * xb, k * yb, b)], .035, 8)
            s.tube([(x * xb, -yb, b), (x * xb, yb, b)], .03, 8)
    block(s, (0, 0, APEX), (.5, .6, .3))
    for y in (-.95, .95):                                                          # the short arm
        beam(s, (-.7, y, ARM_Z), (-13.2, y, ARM_Z), .16, .3)
    for x in np.arange(-1.6, -13.3, -1.45):
        beam(s, (x, -.95, ARM_Z), (x, .95, ARM_Z), .1, .14)
    block(s, (-5.2, 0, ARM_Z + .17), (8.4, 1.8, .04), 1)
    railing(s, [(-1.1, -1.1, ARM_Z + .15), (-9.2, -1.1, ARM_Z + .15)])
    railing(s, [(-1.1, 1.1, ARM_Z + .15), (-9.2, 1.1, ARM_Z + .15)])
    s.tube([(-6.6, -.6, ARM_Z + .75), (-6.6, .6, ARM_Z + .75)], .34, 28, 1)           # hoist: drum, motor, cabinet
    for y in (-.62, .62):
        s.tube([(-6.6, y - .03, ARM_Z + .75), (-6.6, y + .03, ARM_Z + .75)], .5, 28, 2)
    block(s, (-5.5, .3, ARM_Z + .6), (.9, .6, .7), 2)
    block(s, (-3.6, .45, ARM_Z + 1.05), (1.3, .7, 1.7), 3)
    s.tube([(0, 0, APEX), (0, 0, APEX + 1.3)], .025, 8, 1)
    child(s, "head frame", [paint.yellow, paint.zinc, paint.dark, paint.white], top)

    for k in range(5):
        c = Soup()                                                                 # the concrete at the back, hung between the beams
        x = -12.75 + k * .62
        block(c, (x, 0, ARM_Z - .95), (.55, 1.66, 3.1))
        block(c, (x, 0, ARM_Z + .66), (.55, 2.3, .22))
        for y in (-.5, .5):
            c.tube([(x, y, ARM_Z + .77), (x, y, ARM_Z + .95), (x, y + .12, ARM_Z + .95), (x, y + .12, ARM_Z + .77)], .02, 6, 1)
        concrete = child(c, f"concrete {k}", [paint.concrete, paint.zinc], top)
        m = concrete.modifiers.new("edge", "BEVEL")
        m.width, m.segments, m.limit_method = .02, 2, "ANGLE"

    cab(paint, top)
    for k in range(bays):
        o = arm_bay(k, paint)
        o.parent = top
    if bays == ARM_BAYS:
        t = Soup()
        x = 1. + ARM_BAYS * BAY
        block(t, (x + .15, 0, ARM_Z + .3), (.3, 1.5, .5))
        child(t, "arm tip", [paint.yellow], top)
    r = Soup()                                                                     # stays
    for y in (-.8, .8):
        r.tube([(0, y * .3, APEX + .05), (-11.6, y, ARM_Z + .2)], .03, 8)
    if bays == ARM_BAYS:
        for x in (15.6, 31.2):
            r.tube([(0, 0, APEX + .1), (x, 0, ARM_Z + 1.35 - .45 * max(0, (x - 14) / 27))], .032, 8)
    child(r, "stays", [paint.dark], top)
    l = Soup()
    l.ball((0, 0, APEX + 1.35), .1)
    child(l, "warning lamp", [paint.lamp], top)
    return top


def trolley(paint, parent):
    """(trolley, rope, hook). The trolley's origin lies on the lower edge of the arm; rope is 1 m long and gets stretched; the hook's origin is where a load hangs."""
    s = Soup()
    block(s, (0, 0, -.16), (1.5, 1.1, .1))
    for x in (-.55, .55):
        for y in (-.62, .62):
            s.tube([(x, y - .05, .0), (x, y + .05, .0)], .11, 16, 1)
            beam(s, (x, y * .85, -.16), (x, y * .85, .0), .1, .05)
    for y in (-.2, .2):
        s.tube([(0, y - .04, -.3), (0, y + .04, -.3)], .2, 20, 1)
    car = child(s, "trolley", [paint.dark, paint.zinc], parent, (6, 0, ARM_Z - .1))
    r = Soup()
    for x, y in ((-.17, -.2), (.17, -.2), (-.17, .2), (.17, .2)):
        r.tube([(x, y, 0), (x, y, -1)], .016, 6)
    rope = child(r, "hoist rope", [paint.dark], car, (0, 0, -.3))
    h = Soup()
    for y in (-.27, .27):
        block(h, (0, y, .95), (.62, .06, .8))
        block(h, (0, y * 1.12, .95), (.2, .02, .8), 2)
    h.tube([(0, -.22, 1.0), (0, .22, 1.0)], .24, 24, 1)
    block(h, (0, 0, .55), (.4, .5, .16), 2)
    a = np.linspace(2.0, -2.6, 22)
    h.tube([(0, 0, .5), *[(.17 * math.cos(k) * 1., 0, .12 + .17 * math.sin(k)) for k in a]], np.r_[.05, np.linspace(.05, .055, 14), np.linspace(.05, .02, 8)], 12, 2)
    hook = child(h, "hook", [paint.yellow, paint.zinc, paint.dark], car)
    return car, rope, hook


def slings(paint, parent, half=LEG, drop=1.5):
    """Four chains from a hook down to the corners of a hanging piece; origin at the hook."""
    s = Soup()
    for x in (-half, half):
        for y in (-half, half):
            s.tube([(0, 0, -.04), (x, y, -drop)], .02, 6)
            block(s, (x, y, -drop + .03), (.12, .12, .1))
    return child(s, "slings", [paint.zinc], parent)


# ---- the cage

def cage(paint, parent):
    """The climbing cage; origin = the joint it hangs under. Three sides braced, the +x side open where the new piece comes in."""
    root, s, P = empty("cage", parent), Soup(), POST
    for x in (-P, P):
        for y in (-P, P):
            beam(s, (x, y, CAGE_LOW), (x, y, .92), .2)
            beam(s, (x, y, .74), (x * .66, y * .66, .74), .16, .2)                    # it hangs on the neck by four arms
    ring = [(-P, -P), (P, -P), (P, P), (-P, P)]
    for z, w, open_side in ((.80, .2, 0), (-4.95, .26, 0), (-7.1, .14, 0), (CAGE_LOW + .1, .22, 0), (-2.4, .1, 1)):
        for k in range(4):
            if open_side and k in (0, 1):                                          # nothing across the opening, nor before the lens
                continue
            beam(s, (*ring[k], z), (*ring[(k + 1) % 4], z), w)
    for k in range(4):
        a, b = ring[k], ring[(k + 1) % 4]
        s.tube([[(*b, CAGE_LOW + .1), (*a, -7.1)]] if k == 3 else [[(*a, -7.1), (*b, -4.95)], [(*b, CAGE_LOW + .1), (*a, -7.1)]], .05, 10)     # k = 3 is the jack's side
        if k in (2, 3):
            s.tube([[(*a, -4.95), (*b, -2.4)], [(*b, -2.4), (*a, .80)]], .05, 10)
        if k == 0:
            for q, d in ((a, 1), (b, -1)):
                beam(s, (q[0], q[1], -4.1), (q[0] + d * .7, q[1], -4.85), .09)
    for z in (-5.35, -8.75):                                                       # guide rollers on the mast's legs
        for x in (-1, 1):
            for y in (-1, 1):
                block(s, (x * 1.24, y * P, z), (.34, .2, .3))
                s.tube([(x * 1.13, y * 1.16 - .06, z), (x * 1.13, y * 1.16 + .06, z)], .13, 18, 1)
                s.tube([(x * 1.16 - .06, y * 1.1, z + .32), (x * 1.16 + .06, y * 1.1, z + .32)], .1, 18, 1)
    out, zp = 2.35, -5.5                                                           # walkway round the cage
    for a, b in (((-out, -1.95), (out, -1.95)), ((-out, 1.95), (out, 1.95))):
        block(s, (0, a[1], zp), (2 * out, .8, .06), 1)
    block(s, (1.98, 0, zp), (.76, 3.1, .06), 1)
    for x in np.arange(-2.2, 2.3, .55):
        for y in (-1.95, 1.95):
            beam(s, (x, y - .4, zp - .06), (x, y + .4, zp - .06), .05, .08)
    railing(s, [(out, -2.35, zp), (-out, -2.35, zp), (-out, -1.6, zp)], 1.05, 2)      # none on the jack's side: it has to be seen
    railing(s, [(-out, 1.6, zp), (-out, 2.35, zp), (out, 2.35, zp)], 1.05, 2)
    for x in (-P, P):
        for y, o in ((-P, -2.3), (P, 2.3)):
            beam(s, (x, o, zp - .1), (x, y, zp - 1.0), .07)
    beam(s, (-P, -P, -4.12), (-P, P, -4.12), .2, .3)                               # the jack pushes up against this one
    for y in (-.95, .95):                                                          # outriggers that carry the tray
        beam(s, (P, y, -4.62), (5.0, y, -4.62), .16, .24)
        beam(s, (4.3, y, -4.7), (P, y, -7.0), .12)
    beam(s, (4.95, -.95, -4.62), (4.95, .95, -4.62), .14, .2)
    child(s, "cage frame", [paint.cage, paint.zinc, paint.yellow], root)
    return root


def tray(paint, parent):
    """The drawer under the new piece: two rails on rollers. Origin where the piece stands on it."""
    s = Soup()
    for y in (-.6, .6):
        beam(s, (-1.12, y, -.055), (1.3, y, -.055), .12, .1)
    for x in (1.0, 1.3):
        beam(s, (x, -1.05, -.075), (x, 1.05, -.075), .1, .12)
    for x in (.8, 1.2):
        for y in (-.95, .95):
            s.tube([(x, y - .07, -.2), (x, y + .07, -.2)], .11, 16, 1)
            block(s, (x, y * .8, -.13), (.08, .3, .08))
    return child(s, "tray", [paint.cage, paint.zinc], parent)


def jack(paint, parent):
    """(cylinder, rod, foot). The cylinder hangs in the cage at x = -1.13 between -4.1 and -6.55; the rod is 1 m long below its origin and gets stretched; the foot stands on a lug of the mast."""
    s, x = Soup(), -1.13
    s.tube([(x, 0, z) for z in (-6.55, -6.52, -6.36, -6.36, -4.42, -4.42, -4.27, -4.24)], [.12, .175, .175, .15, .15, .17, .17, .12], 36)
    for z in (-6.44, -4.35):
        for a in np.arange(8) * math.pi / 4 + .2:
            hexhead(s, (x + .145 * math.cos(a), .145 * math.sin(a), z + (.09 if z > -6 else -.09)), (0, 0, 1 if z > -6 else -1), .022, .025, 1)
    beam(s, (x, -.12, -4.14), (x, .12, -4.14), .3, .24, 2)
    for y, z in ((-.2, -4.5), (.2, -6.3)):                                         # oil hoses to the pump on the walkway
        s.tube([(x - .1, y * .5, z), (x - .32, y, z + .02), (x - .42, .5, z - .30), (x - .46, 1.2, -5.0), (x - .6, 1.75, -5.0)], .024, 10, 3)
    block(s, (x - .7, 1.95, -5.14), (.9, .5, .62), 4)
    s.tube([(x - .9, 1.95, -4.83), (x - .9, 1.95, -4.55)], .15, 20, 2)
    for z in (-4.5, -6.25):
        s.tube([(x, 0, z - .05), (x, 0, z + .05)], .158, 36, 4)
    body = child(s, "jack", [paint.cream, paint.zinc, paint.dark, paint.rubber, paint.red], parent)
    r = Soup()
    r.tube([(0, 0, .0), (0, 0, -1)], .095, 32)
    rod = child(r, "jack rod", [paint.chrome], parent, (x, 0, -6.5))
    f = Soup()
    f.tube([(0, 0, .22), (0, 0, .17), (0, 0, .06), (0, 0, .0)], [.1, .15, .17, .17], 28)
    for y in (-.21, .21):
        block(f, (.0, y, .04), (.26, .05, .3))
    foot = child(f, "jack foot", [paint.dark], None)
    return body, rod, foot


def bolt(name, paint, parent):
    """One big bolt of the joint: head towards -y, shank in +y. Origin = under the head."""
    s = Soup()
    hexhead(s, (0, 0, 0), radius=.092, length=.09)
    s.tube([(0, .0, 0), (0, .36, 0)], .042, 14, 1)
    s.tube([(0, y, 0) for y in np.linspace(.2, .36, 25)], [.050 if k % 2 else .041 for k in range(25)], 14, 1)
    return child(s, name, [paint.red, paint.zinc], parent)


def chain(name, paint, parent):
    """The thin chain that keeps a loose bolt from falling: 1 m along -z, gets stretched."""
    s = Soup()
    n = 18
    for k in range(n):
        d = np.array([.016, 0, 0]) if k % 2 else np.array([0, .016, 0])
        z = -k / n
        s.tube([(0, 0, z) + d, (0, 0, z - .06) + d], .006, 5)
        s.tube([(0, 0, z) - d, (0, 0, z - .06) - d], .006, 5)
    return child(s, name, [paint.zinc], parent)


# ---- ties to the building

def collar(paint, side):
    """Half of the steel frame that closes round the mast; side -1 or +1 along y. Origin = middle of the mast."""
    s, C = Soup(), 1.32
    beam(s, (-C - .15, side * C, 0), (C + .15, side * C, 0), .26, .34)
    for x in (-C, C):
        beam(s, (x, side * C, 0), (x, side * .02, 0), .26, .34)
        block(s, (x, side * .1, 0), (.36, .1, .5))
        block(s, (x * .82, side * 1.08, 0), (.2, .16, .22), 1)                      # wedges against the leg
        for z in (-.17, .17):
            hexhead(s, (x + .18 * np.sign(x), side * .1, z), (np.sign(x), 0, 0), .05, .05, 1)
    for x in (-C, C):
        block(s, (x, side * (C + .22), 0), (.34, .22, .42))
    return s.object(f"collar {side}", [paint.tie, paint.zinc])


def strut(name, paint, length):
    """A tie from the building to the collar: origin at the wall, along +x, `length` metres, with a turnbuckle and a pin at each end."""
    s = Soup()
    s.tube([(.25, 0, 0), (length - .25, 0, 0)], .105, 20)
    s.tube([(length * .62, 0, 0), (length * .62 + .5, 0, 0)], .15, 8, 1)
    for x in (.14, length - .14):
        block(s, (x, 0, 0), (.34, .07, .26))
        s.tube([(x + (.1 if x > 1 else -.1), 0, -.2), (x + (.1 if x > 1 else -.1), 0, .2)], .05, 14, 1)
    return s.object(name, [paint.tie, paint.zinc])


def bracket(paint, at):
    s = Soup()
    block(s, (.06, 0, 0), (.1, .7, .62))
    for z in (-.13, .13):
        block(s, (-.12, 0, z), (.36, .3, .05))
    for y in (-.26, .26):
        for z in (-.22, .22):
            hexhead(s, (.01, y, z), (-1, 0, 0), .04, .04, 1)
    o = s.object("wall bracket", [paint.tie, paint.zinc])
    o.location = at
    return o


# ---- the smaller cranes

def derrick(name, coat, paint, k=1.):
    """Roof crane: a post held by two stiff legs, a boom that hinges at its foot, a winch. k scales it. Returns (root, boom, turning post).
    The boom lies along +x of the post; tip at boom-local (BOOM * k, 0, 0)."""
    root, s = empty(name), Soup()
    for a in (math.radians(135), math.radians(225)):
        d = np.array([math.cos(a), math.sin(a), 0])
        beam(s, (0, 0, .15 * k), d * 5.2 * k + (0, 0, .15 * k), .24 * k, .3 * k)
        beam(s, d * 5.0 * k + (0, 0, .3 * k), (0, 0, 5.4 * k), .2 * k)
        block(s, tuple(d * 5.2 * k + (0, 0, .15 * k)), (.7 * k, .7 * k, .36 * k), 1)
    beam(s, (-3.68 * k, -3.68 * k, .15 * k), (-3.68 * k, 3.68 * k, .15 * k), .2 * k, .26 * k)
    block(s, (0, 0, .12 * k), (1.3 * k, 1.3 * k, .24 * k), 1)
    child(s, name + " legs", [coat, paint.dark], root)
    post, p = empty(name + " post", root), Soup()
    p.tube([(0, 0, .24 * k), (0, 0, .5 * k)], .5 * k, 32, 1)
    beam(p, (0, 0, .4 * k), (0, 0, 5.5 * k), .34 * k)
    block(p, (.35 * k, 0, .62 * k), (.6 * k, .7 * k, .4 * k))
    p.tube([(0, -.2 * k, 5.6 * k), (0, .2 * k, 5.6 * k)], .22 * k, 20, 1)
    block(p, (-1.05 * k, 0, .62 * k), (1.7 * k, 1.1 * k, .1 * k))
    p.tube([(-1.3 * k, -.45 * k, 1.0 * k), (-1.3 * k, .45 * k, 1.0 * k)], .3 * k, 24, 1)
    for y in (-.47, .47):
        p.tube([(-1.3 * k, (y - .03) * k, 1.0 * k), (-1.3 * k, (y + .03) * k, 1.0 * k)], .42 * k, 24, 2)
    child(p, name + " post frame", [coat, paint.zinc, paint.dark], post)
    boom = boom_mesh(name + " boom", coat, paint, k)
    boom.parent, boom.location = post, (.55 * k, 0, .75 * k)
    return root, boom, post


BOOM = 13.


def boom_mesh(name, coat, paint, k=1.):
    b = Soup()
    truss(b, (.5 * k, 0, 0), ((BOOM - .4) * k, 0, 0), .8 * k, 11, .1 * k, .03 * k, taper=.35)
    beam(b, (0, 0, 0), (.6 * k, 0, 0), .5 * k, .16 * k)
    b.tube([(BOOM * k, -.2 * k, 0), (BOOM * k, .2 * k, 0)], .24 * k, 20, 1)
    beam(b, ((BOOM - .6) * k, 0, 0), (BOOM * k, 0, 0), .3 * k, .2 * k)
    return b.object(name, [coat, paint.zinc])


def truck(paint):
    """The crane on wheels: origin on the road under its turntable, cab towards +x. The boom is a separate object, hinge at (-1.6, 0, 2.6)."""
    s = Soup()
    block(s, (0, 0, 1.15), (12.4, 2.5, .5), 1)
    block(s, (-.4, 0, 1.52), (9.4, 2.7, .22))
    for x in (-4.6, -3.1, 1.2, 2.7, 4.6):
        for y in (-1.1, 1.1):
            s.tube([(x, y - .2, .62), (x, y - .17, .62), (x, y + .17, .62), (x, y + .2, .62)], [.5, .62, .62, .5], 28, 2)
            s.tube([(x, y - .21 if y < 0 else y + .19, .62), (x, y - .19 if y < 0 else y + .21, .62)], .34, 20, 3)
            s.ball((x, y * 1.18, .62), .12, mat=1)
    P = [[(4.7, y, .8), (6.6, y, .8), (6.75, y, 1.7), (6.45, y, 2.75), (4.7, y, 2.8)] for y in (-1.28, 1.28)]
    s.add(np.array(P)[::-1], 0, close=True, smooth=False)
    for y in (-1.28, 1.28):
        q = np.array([(4.7, y, .8), (6.6, y, .8), (6.75, y, 1.7), (6.45, y, 2.75), (4.7, y, 2.8)])
        s.add(np.stack([np.repeat(q.mean(0)[None], 6, 0), np.r_[q, q[:1]]][:: 1 if y < 0 else -1]), 0, smooth=False)
        s.add([[(4.95, y * 1.012, 1.75), (6.55, y * 1.012, 1.75)], [(4.95, y * 1.012, 2.6), (6.35, y * 1.012, 2.6)]], 4, smooth=False)
    s.add([[(6.775, -1.15, 1.72), (6.775, 1.15, 1.72)], [(6.5, -1.15, 2.66), (6.5, 1.15, 2.66)]], 4, smooth=False)
    block(s, (-1.4, 0, 1.95), (3.2, 2.4, .7))
    block(s, (-3.6, 0, 2.2), (1.4, 2.6, 1.3), 1)
    block(s, (.2, -.95, 2.4), (1.5, .85, 1.6))
    block(s, (.25, -.95, 2.65), (1.54, .88, .8), 4)
    for x in (-5.4, 3.7):                                                          # outriggers
        for y in (-3.1, 3.1):
            beam(s, (x, 0, 1.0), (x, y, 1.0), .3, .3)
            beam(s, (x, y, 1.0), (x, y, .1), .2, .2, 3)
            block(s, (x, y, .06), (.7, .7, .1), 1)
    body = s.object("truck crane", [paint.white, paint.dark, paint.rubber, paint.zinc, materials.pane()])
    b = Soup()
    at = 0.
    for k, long in enumerate((11., 11., 10.5, 10., 9.)):                            # telescope, each length thinner
        w = .95 - .13 * k
        beam(b, (max(0, at - .6), 0, 0), (at + long, 0, 0), w * .8, w, 0)
        beam(b, (at + long - .3, 0, 0), (at + long, 0, 0), w * .9, w * 1.12, 1)
        at += long
    block(b, (at + .2, 0, -.1), (.7, .5, .8), 1)
    boom = b.object("truck boom", [paint.white, paint.dark])
    boom["long"] = at + .3
    return body, boom


# ---- a car on a jack, seen from the side at arm's length

def car_corner(paint):
    """(car, wheel, jack ram, jack body): the rear corner of a car, just what the picture shows. Wheel centre at (0, 0, .33), side of the car towards -y."""
    coat = paint.car
    s, R = Soup(), .405
    a = np.radians(np.linspace(-14, 194, 40))
    inner = np.stack([R * np.cos(a), a * 0 - .02, .35 + R * np.sin(a)], -1)
    d = np.stack([np.cos(a), np.sin(a)], -1)
    reach = np.minimum(1.05 / np.maximum(np.abs(d[:, 0]), 1e-6), np.where(d[:, 1] > 0, .62 / np.maximum(d[:, 1], 1e-6), .115 / np.maximum(-d[:, 1], 1e-6)))
    outer = np.stack([d[:, 0] * reach, a * 0 - .0, .35 + d[:, 1] * reach], -1)
    t = np.linspace(0, 1, 16)[:, None, None]
    P = inner + (outer - inner) * t
    P[..., 1] += .030 * np.cos(np.clip(t[..., 0] / .16, 0, 1) * math.pi / 2) * -1 + .05 * np.clip((P[..., 2] - .62) / .5, 0, 1) ** 2      # flare at the arch, curve above
    s.add(P, 0)
    s.tube(inner + (0, -.035, 0), .011, 10, 0)
    for x0, x1 in ((-3.2, -1.0), (1.0, 1.6)):
        z = np.linspace(.235, .97, 18)
        y = .05 * np.clip((z - .62) / .5, 0, 1) ** 2
        s.add([[(x, yy, zz) for x in np.linspace(x0, x1, 12)] for yy, zz in zip(y, z)], 0)
    s.tube([(-3.2, -.012, .60), (-1.2, -.012, .60)], .012, 8, 0)                    # crease along the doors
    block(s, (-1.9, .0, .25), (2.7, .1, .10), 1)                                  # sill
    for x in (-1.06, -2.25):
        beam(s, (x, -.006, .27), (x + (.10 if x > -2 else 0), .035, .97), .02, .008, 1)
    beam(s, (-3.2, .045, .955), (1.6, .045, .955), .06, .02, 1)
    s.add([[(x, .07 + .16 * k, .97 + .42 * k) for x in (-3.2, .5 - .55 * k)] for k in (0, 1)], 2, smooth=False)
    block(s, (.0, .5, .5), (1.5, .8, .5), 1)                                       # dark wheel house
    block(s, (-2., .8, .3), (3.4, 1.3, .12), 1)
    car = s.object("car", [coat, paint.trim, materials.pane()])
    w = Soup()                                                                     # wheel: tyre, rim, five pairs of spokes, brake disc
    lathe(w, [(-.02, .232), (-.040, .243), (-.047, .262), (-.049, .285), (-.042, .31), (-.028, .324), (-.01, .33), (.16, .33), (.19, .31), (.2, .28)])
    for k in np.arange(60) * math.pi / 30:
        c, e = math.cos(k), math.sin(k)
        for y in (.02, .12):
            beam(w, (c * .331, y - .03, e * .331), (c * .331, y + .03, e * .331), .016, .006, 0)
    lathe(w, [(-.026, .240), (-.044, .238), (-.047, .230), (-.044, .222), (-.030, .214), (.10, .205)], mat=1)
    w.tube([(0, .07, 0), (0, .0701, 0)], [.205, .001], 48, 2)
    w.tube([(0, .03, 0), (0, .0301, 0), (0, .05, 0)], [.001, .145, .145], 48, 3)
    for k in range(5):
        k = k * 2 * math.pi / 5 + .3
        for q in (-.17, .17):
            a0, a1 = k + q * .9, k + q
            w.tube([(.045 * math.cos(k), -.040, .045 * math.sin(k)), (.13 * math.cos(a0), -.044, .13 * math.sin(a0)), (.216 * math.cos(a1), -.034, .216 * math.sin(a1))], [.024, .0165, .018], 14, 1)
        hexhead(w, (.047 * math.cos(k + .63), -.062, .047 * math.sin(k + .63)), radius=.0095, length=.012, mat=3)
    w.tube([(0, -.075, 0), (0, -.0749, 0), (0, -.068, 0), (0, -.02, 0)], [.001, .026, .031, .074], 40, 1)
    wheel = w.object("wheel", [paint.tyre, paint.alloy, paint.trim, paint.zinc])
    j = Soup()                                                                     # bottle jack
    block(j, (0, 0, .014), (.17, .15, .028))
    j.tube([(0, 0, z) for z in (.02, .03, .14, .150, .1501)], [.060, .058, .058, .044, .001], 40)
    j.tube([(0, 0, z) for z in (.150, .164, .1641)], [.034, .034, .02], 32, 1)
    j.tube([(.062, -.035, .02), (.062, -.035, .095)], .018, 18)
    j.tube([(.062, -.035, .088), (.10, -.085, .105), (.30, -.32, .20)], .0095, 12, 1)
    body = j.object("bottle jack", [paint.red, paint.chrome])
    q = Soup()
    q.tube([(0, 0, -.24), (0, 0, .0)], .024, 28, 0)
    q.tube([(0, 0, -.008), (0, 0, .0), (0, 0, .012), (0, 0, .014)], [.024, .036, .036, .004], 28, 0)
    ram = q.object("jack ram", [paint.chrome])
    return car, wheel, ram, body
