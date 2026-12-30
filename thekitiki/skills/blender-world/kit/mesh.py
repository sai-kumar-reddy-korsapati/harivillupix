# SPDX-License-Identifier: GPL-3.0-or-later
"""Many small shapes as one mesh, built with numpy: grids, tubes, balls, leaves.

Everything is a grid of points P with shape (count, rows, columns, 3), in metres. Two numbers ride on every point and reach the
shader as attributes: sway (0 fixed .. 1 loose tip, moves in the wind) and tint (0 dark .. 1 yellow, shifts leaf colour).
"""
import bpy
import numpy as np

UP = np.array([0., 0., 1.])


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _link(obj, collection=None):
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


class Soup:
    """Collects grids and turns them into one mesh object."""

    def __init__(self):
        self.v, self.q, self.m, self.s, self.t, self.n, self.sm = [], [], [], [], [], 0, []

    def add(self, P, mat=0, sway=0., tint=.5, close=False, smooth=True):
        P = np.asarray(P, float)
        if P.ndim == 3:
            P = P[None]
        n, r, c, _ = P.shape
        idx = np.arange(n * r * c).reshape(n, r, c) + self.n
        if close:
            idx = np.concatenate([idx, idx[:, :, :1]], 2)
        q = np.stack([idx[:, :-1, :-1], idx[:, :-1, 1:], idx[:, 1:, 1:], idx[:, 1:, :-1]], -1).reshape(-1, 4)
        self.v.append(P.reshape(-1, 3))
        self.q.append(q)
        self.m.append(np.full(len(q), mat, np.int32))
        self.sm.append(np.full(len(q), smooth, bool))
        for store, val in ((self.s, sway), (self.t, tint)):
            val = np.asarray(val, float)
            val = val.reshape(val.shape + (1,) * (3 - val.ndim)) if val.ndim and val.shape[0] == n else val
            store.append(np.broadcast_to(val, (n, r, c)).ravel())
        self.n += n * r * c
        return self

    def tube(self, path, radius, sides=8, mat=0, sway=0., tint=.5, inside=False):
        """Tubes along paths: path (n, r, 3) or (r, 3), radius broadcastable to (n, r). inside=True turns the faces inwards: the bore of a pipe that will be cut open."""
        path = np.asarray(path, float)
        path = path[None] if path.ndim == 2 else path
        n, r, _ = path.shape
        radius = np.broadcast_to(np.asarray(radius, float), (n, r))
        d = unit(np.gradient(path, axis=1))
        ref = np.where(np.abs(d[..., 2:]) > .9, np.array([1., 0, 0]), UP)
        a = unit(np.cross(d, ref))
        b = np.cross(d, a)
        th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        P = path[:, :, None] + radius[..., None, None] * (a[:, :, None] * np.cos(th)[:, None] + b[:, :, None] * np.sin(th)[:, None])
        sw = np.broadcast_to(np.asarray(sway, float), (n, r))[..., None]
        return self.add(P[:, :, ::-1] if inside else P, mat, np.broadcast_to(sw, (n, r, sides)), tint, close=True)

    def ball(self, at, radius, squash=1., mat=0, tint=.5, sway=0., sides=8, rows=6):
        """Small balls: nuts, fruit, heads (at: (n, 3))."""
        at = np.atleast_2d(np.asarray(at, float))
        ph, th = np.linspace(0, np.pi, rows), np.linspace(0, 2 * np.pi, sides, endpoint=False)
        S = np.stack([np.sin(ph)[:, None] * np.cos(th), np.sin(ph)[:, None] * np.sin(th), np.cos(ph)[:, None] * squash * np.ones(sides)], -1)
        rad = np.broadcast_to(np.asarray(radius, float), (len(at),))
        return self.add((at[:, None, None] + S[None] * rad[:, None, None, None])[:, ::-1], mat, sway, tint, close=True)

    def leaves(self, B, D, L, W, rows=3, droop=.3, fold=.0, shape='leaf', mat=0, sway=(0., 1.), tint=.5, up=UP, curl=0.):
        """Leaves from base B along D: width follows shape, droop bends them down with length, fold makes a V section."""
        B, D = np.atleast_2d(B).astype(float), unit(np.atleast_2d(D).astype(float))
        n = len(B)
        L, W = np.broadcast_to(np.asarray(L, float), (n,)), np.broadcast_to(np.asarray(W, float), (n,))
        droop = np.broadcast_to(np.asarray(droop, float), (n,))
        t = np.linspace(0, 1, rows)
        prof = {'leaf': np.sin(np.pi * np.clip(t * .93 + .05, 0, 1)) ** .8, 'blade': np.clip(1 - t, .04, 1) ** .6 * np.clip(t * 8 + .5, 0, 1),
                'strip': np.where(t > .8, .45, 1.), 'flat': np.where(t > .95, .8, 1.), 'heart': np.sin(np.pi * np.clip(t * .85 + .15, 0, 1)) ** .6, 'round': np.sqrt(np.clip(1 - (2 * t - 1) ** 2, .02, 1))}[shape]
        mid = B[:, None] + D[:, None] * (L[:, None] * t)[..., None]
        mid[..., 2] -= (droop * L)[:, None] * t ** 2
        ref = np.broadcast_to(up, D.shape)
        side = np.cross(D, ref)
        bad = np.linalg.norm(side, axis=1) < .05
        side[bad] = np.cross(D[bad], np.array([1., .3, 0]))
        side = unit(side)
        w = (W[:, None] * prof * .5)[..., None] * side[:, None]
        if fold:
            nrm = unit(np.cross(side, D))
            drop = (W[:, None] * prof * .5 * fold)[..., None] * nrm[:, None]
            P = np.stack([mid - w + drop, mid, mid + w + drop], 2)
        else:
            P = np.stack([mid - w, mid + w], 2)
        sw = np.linspace(sway[0], sway[1], rows)[None, :, None] ** 1.5
        return self.add(P, mat, np.broadcast_to(sw, P.shape[:3]), tint)

    def object(self, name, mats, link=None):
        """Make the object; link is a collection (default: the scene)."""
        v, q = np.concatenate(self.v), np.concatenate(self.q)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(v))
        me.vertices.foreach_set('co', v.astype(np.float32).ravel())
        me.loops.add(len(q) * 4)
        me.loops.foreach_set('vertex_index', q.astype(np.int32).ravel())
        me.polygons.add(len(q))
        me.polygons.foreach_set('loop_start', np.arange(0, len(q) * 4, 4, dtype=np.int32))
        me.polygons.foreach_set('material_index', np.concatenate(self.m))
        for nm, vals in (('sway', self.s), ('tint', self.t)):
            a = me.attributes.new(nm, 'FLOAT', 'POINT')
            a.data.foreach_set('value', np.concatenate(vals).astype(np.float32))
        me.update(calc_edges=True)
        me.polygons.foreach_set('use_smooth', np.concatenate(self.sm))
        for m in mats:
            me.materials.append(m)
        return _link(bpy.data.objects.new(name, me), link)


def curve(points, n=24):
    """Smooth path through a few points."""
    p = np.asarray(points, float)
    t = np.linspace(0, len(p) - 1, n)
    i = np.minimum(t.astype(int), len(p) - 2)
    u = (t - i)[:, None]
    e = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    a, b, c, d = e[i], e[i + 1], e[i + 2], e[i + 3]
    return .5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)
