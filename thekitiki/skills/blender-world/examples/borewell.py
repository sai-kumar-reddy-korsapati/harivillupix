# SPDX-License-Identifier: GPL-3.0-or-later
"""Six seconds of one shot: a drill goes down through soil into rock, opens a sloping crack, and water rises in the pipe.

  python scripts/launch.py run_scene examples/borewell.py --seconds 6 --frames 1,48,88,140

Written the way every scene here is: sizes as named metres, the state of the world as functions of film seconds, then the place,
the main thing, what it does, the light, the camera, finish(). The crack is drawn much wider than a real one, so it can be read.
"""
import math
from types import SimpleNamespace

import numpy as np

from kit import ground, light, materials, place
from kit.finish import finish
from kit.mesh import Soup
from kit.timeline import bake, film, path, spoken, through

# ---- sizes, metres
PIPE, WALL, BORE = .16, .038, .215                 # radii: outside of the pipe, its wall, the hole it drills
LENGTH, BIT = 8.4, .42                             # the pipe above the bit, the bit
CRACK = [(-2.9, -7.95), (-1.6, -7.2), (-.7, -7.0), (.25, -6.52), (1.2, -6.3), (2.2, -5.7), (3.5, -5.35)]
DEEPEST = 6.95                                     # where the tip of the bit stops
FLOOR = -DEEPEST + BIT                             # z of the pipe's lower end then


def story(hit):
    """The state of the world at any film second, hung on the one moment that matters: the bit meets the crack."""
    rest = hit + .4                                                                          # the drill stops
    return SimpleNamespace(
        hit=hit, rest=rest,
        depth=through((-.5, .95), (0, 1.35), (hit * .39, 3.3), (hit * .57, 4.25), (hit, 6.6), (rest, DEEPEST)),      # of the tip; rock is slower than soil
        turns=through((-.5, -.7), (0, 0), (hit, 4.6), (rest + .25, 4.95)),
        level=through((hit + .1, FLOOR - .01), (hit + .6, FLOOR + .7), (hit + 1.85, -4.55), (hit + 3.05, -4.2)))     # of the water


def box(name, center, size, mat, bevel=.02):
    """A box with real size (no scale), so its surface is not stretched."""
    x, y, z = (s / 2 for s in size)
    o = ground._mesh(name, [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)],
                     [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], [mat])
    o.location = center
    m = o.modifiers.new("edge", "BEVEL")
    m.width, m.segments = bevel, 2
    return o


def pipe_mesh(name):
    """Tube with a wall, a joint every two metres and a weld that winds round it: without a mark nobody sees it turn. Origin = its lower end."""
    s, z = Soup(), np.linspace(0, LENGTH, 30)
    line = np.stack([z * 0, z * 0, z], -1)
    s.tube(line, PIPE, 40)
    s.tube(line, PIPE - WALL, 40, inside=True)
    for k in np.arange(1.1, LENGTH, 2.):
        s.tube([(0, 0, k - .13), (0, 0, k - .11), (0, 0, k + .11), (0, 0, k + .13)], [PIPE, PIPE + .028, PIPE + .028, PIPE], 40, 1)
    a = np.linspace(0, LENGTH / .9 * 2 * math.pi, 400)
    s.tube(np.stack([np.cos(a) * PIPE, np.sin(a) * PIPE, a / 2 / math.pi * .9], -1), .011, 6, 1)
    return s.object(name, [materials.painted_metal("#e8741a", wear=.04, dirt=.15), materials.steel("#c9ccd0")])


def bit_mesh():
    """Crown with three rows of buttons, tip at the origin."""
    s = Soup()
    s.tube([(0, 0, z) for z in (.0, .05, .16, .30, .36, BIT)], [.10, BORE * .93, BORE * .95, BORE * .9, PIPE, PIPE], 32)
    for r, z, n in ((.07, .02, 5), (.15, .045, 9), (BORE * .93, .10, 12)):
        a = np.arange(n) * 2 * math.pi / n
        s.ball(np.stack([np.cos(a) * r, np.sin(a) * r, a * 0 + z], -1), .026, mat=1)
    for a in np.arange(4) * math.pi / 2:
        s.tube([(math.cos(a + k) * BORE * .93, math.sin(a + k) * BORE * .93, .12 + k * .22) for k in np.linspace(0, .9, 8)], .02, 6, 1)
    return s.object("bit", [materials.steel("#8d9196", rough=.4), materials.metal("brass", rough=.2)])


def spray(clock, now, count=70):
    """Crumbs thrown out at the top of the hole while the drill turns. Each flight is worked out from its start; size 0 at both ends hides the way back."""
    rng, mat = np.random.default_rng(5), [materials.soil("red"), materials.gravel("#8b7768")]
    for i in range(count):
        s = Soup()
        s.ball((0, 0, 0), rng.uniform(.02, .06), .7, sides=6, rows=4)
        o = s.object("crumb", [mat[i % 2]])
        o["loose"] = True
        way, out, up, wait = rng.uniform(0, 6.28), rng.uniform(.5, 1.6), rng.uniform(2., 4.2), rng.uniform(0, 1.)
        air = 2 * up / 9.81 + .06

        def age(t):
            return (t + 5 - wait) % 1. if t < now.rest else 9.

        def where(t):
            k = min(age(t), air)
            return math.cos(way) * (.2 + out * k), -abs(math.sin(way)) * (.1 + out * k) * .8 - .02, .12 + up * k - 4.905 * k * k

        def size(t):
            k = age(t)
            return (max(0., min(1., k * 20, (air - k) * 20)),) * 3
        bake(o, "location", where, clock=clock)
        bake(o, "scale", size, clock=clock)


def rig(clock, now):
    """Mast, guide and turning head behind the hole; the head comes down with the pipe."""
    yellow, dark, grey = materials.painted_metal("#e0a526", wear=.45), materials.painted_metal("#3a4148", wear=.5), materials.steel("#8c9095", rough=.45)
    for x in (-.42, .42):
        box("mast", (x, .62, 4.4), (.13, .15, 8.8), yellow)
    for i in range(11):
        box("rung", (0, .66, .5 + i * .8), (.8, .06, .07), yellow, .01)
    s = Soup()
    for i in range(10):
        x = .42 if i % 2 else -.42
        s.tube([(x, .66, .5 + i * .8), (-x, .66, 1.3 + i * .8)], .024, 8)
    s.object("brace", [yellow])
    box("deck", (0, 1.7, .42), (2.3, 2.4, .16), dark)
    box("engine", (.55, 2.1, 1.05), (1.1, 1.5, 1.1), yellow, .05)
    box("tank", (-.65, 2.2, .85), (.8, 1.2, .7), dark, .08)
    for x in (-1.05, 1.05):
        box("leg", (x, .75, .28), (.12, .12, .56), grey)
        box("foot", (x, .75, .03), (.42, .42, .07), dark)
    box("guide", (0, .34, .62), (.62, .5, .12), dark)
    head = box("head", (0, .3, 0), (.62, .62, .6), yellow, .05)
    bake(head, "location", lambda t: (0, .3, -now.depth(t) + BIT + LENGTH + .2), clock=clock)


def build(ctx):
    clock = film(ctx)                                                        # first of all: everything below asks it for the time
    now = story(spoken(ctx, 3, "crack") if ctx.lines else 3.35)                # with a voice, the word decides the moment

    # the place, cut open
    land = ground.block([(-13, .15), (-5, .05), (-1.5, .02), (1.5, 0), (5, .1), (13, .3)], 11, (.05, .24, .12, .59), 7,
                        back=16, surface="dry", clock=clock)
    place.country(land)
    place.hills(420, 60, arc=(-40, 40), kind="scrub")
    place.treeline((0, 0, .1), (45, 95), (-35, 35), 44)
    place.trees("round", [(-5.6, 13, 0), (6.8, 15, .1)], far=False, shadow=True)
    rng = np.random.default_rng(2)
    place.grass([(x, y, land.height(x)) for x, y in zip(rng.uniform(-6, 6, 60), .1 + rng.random(60) ** 2 * 5) if abs(x) > 1.3], .3, color="#7d8a35")

    # the hole follows the bit; the crack is a real cleft; its water runs to the hole once the bit is in
    land.hole(0, radius=BORE, depth=lambda t: now.depth(t) + .02, wet=True)
    land.crack(CRACK, width=.40, to=0, start=now.hit, speed=1.8)

    # the pipe: one mesh twice. Under the ground its front half is cut away, above the ground it is whole
    below, above, bit = pipe_mesh("pipe below"), pipe_mesh("pipe above"), bit_mesh()
    materials.cutaway(below, (0, 0, 0), (0, -1, 0), cut="#ffb03a")
    materials.cutaway(above, (0, 0, .10), (0, 0, -1), cut="#e8741a")
    above.scale = (1.04, 1.04, 1)                                            # faces in exactly the same place swallow each other
    for o, up in ((below, BIT), (above, BIT), (bit, 0)):
        bake(o, "location", lambda t, up=up: (0, 0, -now.depth(t) + up), clock=clock)
        bake(o, "rotation_euler", lambda t: (0, 0, 2 * math.pi * now.turns(t)), clock=clock)

    land.water((WALL - PIPE, PIPE - WALL), now.level, bottom=FLOOR, back=.10)        # it climbs inside the open half of the pipe
    rig(clock, now)
    spray(clock, now)

    light.morning(azimuth=-126, height=38, haze=.0016)
    clock.camera(path([(-.5, (2.7, -10.6, 1.9), (.0, 0, -.35), 47),
                       (.6, (2.3, -10.2, .9), (.0, 0, -1.2), 47),
                       (now.hit, (.9, -7.2, -5.2), (.05, 0, -6.1), 46),
                       (now.hit + 3.15, (-.5, -7.0, -4.9), (.0, 0, -5.75), 45)]))
    finish()
