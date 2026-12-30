# SPDX-License-Identifier: GPL-3.0-or-later
"""Construction parts for Soup meshes and scene objects, in metres."""
import math

import bpy
import numpy as np
from mathutils import Vector

from kit.mesh import Soup, _link, unit
from kit.timeline import bake


def beam(s, a, b, width=.1, height=None, mat=0):
    """Add a closed rectangular bar between two points, with dimensions in metres."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    w, h = width, width if height is None else height
    # Stagger the end and side faces by millimetres to prevent flicker at joints.
    thin = .0011 * (len(s.v) // 3 % 7)
    d = unit(b - a)
    a, b, w, h = a + d * thin, b - d * thin, w - min(thin, w * .1), h - min(thin, h * .1)
    side = np.cross(d, (0, 0, 1.)) if abs(d[2]) < .9 else np.array([0, 1., 0])
    side = unit(side)
    up = np.cross(side, d)
    ring = np.array([-side * w - up * h, side * w - up * h, side * w + up * h, -side * w + up * h]) / 2
    s.add(np.stack([b + ring, a + ring]), mat, close=True, smooth=False)
    s.add(np.stack([a + ring[[1, 0]], a + ring[[2, 3]]]), mat, smooth=False)
    s.add(np.stack([b + ring[[0, 1]], b + ring[[3, 2]]]), mat, smooth=False)


def block(s, center, size, mat=0):
    """Add one axis-aligned box in metres with the same joint offsets as beam."""
    x, y, z = center
    beam(s, (x - size[0] / 2, y, z), (x + size[0] / 2, y, z), size[1], size[2], mat)


def boxes(s, center, size, mat=0, bottom=False):
    """Add axis-aligned boxes with broadcastable (n, 3) centres and sizes in metres."""
    c, h = np.atleast_2d(np.asarray(center, float)), np.atleast_2d(np.asarray(size, float)) / 2
    c, h = np.broadcast_arrays(c, h)
    ring = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)])
    P = np.empty((len(c), 2, 4, 3))
    for r, z in ((0, 1), (1, -1)):
        P[:, r, :, :2] = c[:, None, :2] + ring * h[:, None, :2]
        P[:, r, :, 2] = (c[:, 2] + z * h[:, 2])[:, None]
    s.add(P, mat, close=True, smooth=False)
    s.add(P[:, 0][:, [[0, 1], [3, 2]]][:, ::-1][:, :, ::-1], mat, smooth=False)
    if bottom:
        s.add(P[:, 1][:, [[0, 1], [3, 2]]][:, ::-1], mat, smooth=False)


def hexhead(s, at, axis=(0, -1, 0), radius=.085, length=.07, mat=0):
    """Add a hexagonal bolt head and washer along a unit axis, with dimensions in metres."""
    at, axis = np.asarray(at, float), np.asarray(axis, float)
    s.tube([at, at + axis * .015], radius * 1.45, 16, mat)
    a = at + axis * .015
    e = unit(np.cross(axis, (0, 0, 1.) if abs(axis[2]) < .9 else (1., 0, 0)))
    f, th = np.cross(axis, e), np.arange(6) * math.pi / 3
    ring = (np.cos(th)[:, None] * e + np.sin(th)[:, None] * f) * radius
    s.add(np.stack([a + axis * length + ring, a + ring]), mat, close=True, smooth=False)
    s.add(np.stack([a + axis * length + ring * .0, a + axis * length + ring]), mat, close=True, smooth=False)


def lathe(s, profile, sides=72, mat=0):
    """Revolve a profile of (y, radius) pairs in metres around the y axis."""
    p, a = np.asarray(profile, float), np.linspace(0, 2 * math.pi, sides, endpoint=False)
    s.add(np.stack([p[:, 1:] * np.cos(a), np.repeat(p[:, :1], sides, 1), p[:, 1:] * np.sin(a)], -1), mat, close=True)


def railing(s, points, height=1.1, mat=0, post_spacing=1.2):
    """Add rails, posts and a toe board along a path, with dimensions in metres."""
    for a, b in zip(points, points[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        for z, w in ((height, .05), (height * .55, .04)):
            beam(s, a + (0, 0, z), b + (0, 0, z), w, mat=mat)
        beam(s, a + (0, 0, .08), b + (0, 0, .08), .02, .15, mat)
        n = max(1, round(np.linalg.norm(b - a) / post_spacing))
        for k in range(n + 1):
            p = a + (b - a) * k / n
            beam(s, p, p + (0, 0, height), .045, mat=mat)


def truss(s, a, b, width, bays, chord=.12, web=.035, mat=0, up=(0, 0, 1.), taper=1.):
    """Add a square lattice in metres with four chords, zigzag braces and a ring at each bay."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    e = unit(np.cross(d, np.asarray(up, float)))
    if not np.any(e):
        reference = (1., 0, 0) if abs(d[0]) < .9 else (0, 1., 0)
        e = unit(np.cross(d, reference))
    f = np.cross(e, d)
    corner = np.array([e + f, e - f, -e - f, -e + f]) * width / 2
    t = np.linspace(0, 1, bays + 1)
    size = 1 - (1 - taper) * np.maximum(0, np.abs(t - .5) * 2 - .5) * 2
    P = a + (b - a) * t[:, None, None] + corner * size[:, None, None]
    for c in range(4):
        for i in range(bays):
            beam(s, P[i, c], P[i + 1, c], chord, mat=mat)
            s.tube([P[i, c], P[i + 1, (c + 1) % 4]] if i % 2 else [P[i, (c + 1) % 4], P[i + 1, c]], web, 8, mat)
        for i in range(bays + 1):
            s.tube([P[i, c], P[i, (c + 1) % 4]], web, 8, mat)


def empty(name, parent=None, at=(0, 0, 0)):
    """Link an empty at a location in metres, local to its parent when supplied."""
    obj = _link(bpy.data.objects.new(name, None))
    obj.parent, obj.location = parent, at
    return obj


def child(s, name, mats, parent, at=(0, 0, 0)):
    """Link a Soup mesh at a location in metres relative to its parent."""
    obj = s.object(name, mats)
    obj.parent, obj.location = parent, at
    return obj


def copy(o, name, parent=None):
    """Link a new object sharing the source data, at the parent origin (0 m) with a fresh transform."""
    c = _link(bpy.data.objects.new(name, o.data))
    c.parent = parent
    return c


def span(a, b):
    """Return location, Euler rotation and scale to fit a 1 m +z object between two points in metres."""
    a, b = Vector(a), Vector(b)
    d = b - a
    return tuple(a), tuple(d.to_track_quat("Z", "Y").to_euler()), (1, 1, max(d.length, 1e-4))


def line(name, material, radius=.018, *, start=None, end=None, clock=None):
    """Build a straight rope in metres, optionally joining points or functions of film seconds."""
    if (start is None) != (end is None):
        raise ValueError("line needs both endpoints")
    s = Soup()
    s.tube([(0, 0, 0), (0, 0, 1)], radius, 6)
    obj = s.object(name, [material])
    if start is None:
        return obj

    if not callable(start) and not callable(end):
        obj.location, obj.rotation_euler, obj.scale = span(start, end)
        return obj

    def pose(t):
        return span(start(t) if callable(start) else start, end(t) if callable(end) else end)

    for index, key in enumerate(("location", "rotation_euler", "scale")):
        bake(obj, key, lambda t, index=index: pose(t)[index], clock=clock)
    return obj


def panes(s, a, b, z0, z1, n, floors, rng, mat, tilt=.004):
    """Add a grid of individually tinted panes between two xy points and two heights in metres."""
    a, b = np.array(a, float), np.array(b, float)
    out = np.array([(b - a)[1], -(b - a)[0]]) / np.linalg.norm(b - a)
    u, v = np.meshgrid(np.arange(n), np.arange(floors))
    u, v = u.ravel(), v.ravel()
    P = np.empty((len(u), 2, 2, 3))
    for r in (0, 1):
        for c in (0, 1):
            k = rng.normal(0, tilt, len(u))[:, None]
            P[:, r, c, :2] = a + (b - a) * ((u + c) / n)[:, None] + out * k
            P[:, r, c, 2] = z0 + (z1 - z0) * (v + r) / floors
    s.add(P, mat, tint=rng.random(len(u)) ** 1.15, smooth=False)


def house(walls, details, center, size, floors, style, rng, *, back=True, balcony_mat=1):
    """Add a building in metres to wall and detail meshes, with a choice of four facade styles."""
    step, band = {"piers": (3.1, 1.), "bands": (4.6, 1.35),
                  "balconies": (3.6, .5), "glass": (1.6, .35)}[style]
    cx, cy = center
    w, d = size
    h, z0 = 3.2, .15
    H = floors * h + .9
    inset = .32
    a, b, c, e = (cx - w / 2 + inset, cy - d / 2 + inset), (cx + w / 2 - inset, cy - d / 2 + inset), (cx + w / 2 - inset, cy + d / 2 - inset), (cx - w / 2 + inset, cy + d / 2 - inset)
    nx, ny = max(2, round(w / step)), max(2, round(d / step))
    faces = [(a, b, nx), (b, c, ny), (e, a, ny)]
    if back:
        faces.append((c, e, nx))
    for p, q, n in faces:
        panes(details, p, q, z0, z0 + H - .9, n * (1 if style == "glass" else 2), floors, rng, 0, .006)
    F = np.arange(floors + 1)
    boxes(walls, np.stack([F * 0 + cx, F * 0 + cy, z0 + F * h], -1), (w - (0 if style != "glass" else .5), d - (0 if style != "glass" else .5), band), bottom=True)
    if style in ("piers", "balconies"):
        wide = .9 if style == "balconies" else 1.15
        X, Y = np.linspace(cx - w / 2 + wide / 2, cx + w / 2 - wide / 2, nx + 1), np.linspace(cy - d / 2 + wide / 2, cy + d / 2 - wide / 2, ny + 1)
        P = [(x, y, z0 + H / 2) for x in X for y in (cy - d / 2 + .25, cy + d / 2 - .25)]
        boxes(walls, P, (wide, .46, H - .4))
        P = [(x, y, z0 + H / 2) for y in Y for x in (cx - w / 2 + .25, cx + w / 2 - .25)]
        boxes(walls, P, (.46, wide, H - .4))
    if style == "glass":
        X = np.linspace(cx - w / 2 + .3, cx + w / 2 - .3, nx + 1)
        fronts = (cy - d / 2 + .2, cy + d / 2 - .2) if back else (cy - d / 2 + .2,)
        boxes(details, [(x, y, z0 + H / 2) for x in X for y in fronts], (.1, .3, H - .9), 1)
        Y = np.linspace(cy - d / 2 + .3, cy + d / 2 - .3, ny + 1)
        boxes(details, [(x, y, z0 + H / 2) for y in Y for x in (cx - w / 2 + .2, cx + w / 2 - .2)], (.3, .1, H - .9), 1)
    if style == "balconies" and floors > 1:
        X = np.linspace(cx - w / 2, cx + w / 2, nx + 1)
        P = [((x + y) / 2, cy - d / 2 - .55, z0 + f * h + .1) for f in range(1, floors) for k, (x, y) in enumerate(zip(X, X[1:])) if k % 2 == 0]
        boxes(walls, P, (w / nx - .4, 1.3, .18), bottom=True)
        boxes(details, np.array(P) + (0, -.6, .55), (w / nx - .4, .05, 1.0), balcony_mat)
    boxes(walls, [(cx, cy - d / 2 + .12, z0 + H - .1), (cx, cy + d / 2 - .12, z0 + H - .1)], (w, .24, 1.3))
    boxes(walls, [(cx - w / 2 + .12, cy, z0 + H - .1), (cx + w / 2 - .12, cy, z0 + H - .1)], (.24, d, 1.3))
    boxes(details, (cx, cy, z0 + H - .5), (w - .4, d - .4, .1), 3)
    k = rng.uniform(-.2, .2, 2)
    boxes(walls, (cx + k[0] * w, cy + k[1] * d, z0 + H + 1.0), (min(5., w * .35), min(4., d * .35), 2.8))
    for _ in range(int(rng.integers(3, 8))):
        x, y = cx + rng.uniform(-.38, .38) * w, cy + rng.uniform(-.38, .38) * d
        boxes(details, (x, y, z0 + H + .1), (rng.uniform(.8, 2.2), rng.uniform(.8, 1.6), rng.uniform(.8, 1.6)), 1)
    if rng.random() < .35:
        x, y = cx - k[0] * w, cy - k[1] * d
        details.tube([(x, y, z0 + H + 1.), (x, y, z0 + H + 2.9), (x, y, z0 + H + 3.4)], [1.15, 1.15, .1], 18, 4)
        for q in range(4):
            u = q * math.pi / 2 + .78
            beam(details, (x + math.cos(u), y + math.sin(u), z0 + H - .5), (x + math.cos(u), y + math.sin(u), z0 + H + 1.1), .1, mat=1)
